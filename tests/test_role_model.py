from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from role_model import b0_highest, b1_rules, compare
from role_model.emit import build_annotation, validated
from role_model.notes import note_id, prepare_notes, relative_quantities
from src.schemas.validation import ValidationError, validate_role_annotation


def note(track: str, onset: float, duration: float, pitch: int, voice: str | None = None) -> dict:
    return {
        "track_id": track,
        "track_name": track,
        "voice_id": voice or f"{track}_ch0",
        "onset": onset,
        "duration": duration,
        "pitch": pitch,
        "velocity": 80,
    }


def note_data(notes: list[dict], duration: float = 4.0) -> dict:
    tracks = sorted({n["track_id"] for n in notes})
    return {
        "schema_version": "1.0.0",
        "song_id": "fixture",
        "duration": duration,
        "tempo": 120.0,
        "time_signature": "4/4",
        "tracks": [{"track_id": t, "name": t, "note_count": sum(1 for n in notes if n["track_id"] == t)} for t in tracks],
        "note_events": notes,
    }


# ----------------------------------------------------------------- note ids


def test_note_id_is_stable_and_content_derived():
    """Ids must survive re-ingest; they are the only handle a label has."""
    first = prepare_notes(note_data([note("track_1", 1.5, 0.5, 60)]))
    second = prepare_notes(note_data([note("track_1", 1.5, 0.5, 60)]))
    assert first[0]["note_id"] == second[0]["note_id"] == "track_1:1.5000:60"
    assert note_id({"track_id": "track_2", "onset": 0.25, "pitch": 72}) == "track_2:0.2500:72"


# ------------------------------------------------------------------------ B0


def test_b0_calls_the_top_of_a_chord_the_melody():
    notes = prepare_notes(note_data([
        note("track_1", 0.0, 1.0, 72),
        note("track_1", 0.0, 1.0, 64),
        note("track_1", 0.0, 1.0, 60),
    ]))
    prediction = b0_highest.predict(notes)
    by_pitch = {n["pitch"]: prediction[n["note_id"]]["role"] for n in notes}
    assert by_pitch == {72: "PRIMARY_MELODY", 64: "ACCOMPANIMENT", 60: "ACCOMPANIMENT"}


def test_b0_does_not_call_a_briefly_topmost_note_the_melody():
    """Register crossing: a long note that only leads 30% of its life.

    This is the failure mode `hard_set_design.md` requires the set to cover,
    and the reason B0 thresholds on duration rather than on onset.
    """
    notes = prepare_notes(note_data([
        # Held low note: top only while the higher line is silent (0.0-0.3).
        note("track_1", 0.0, 1.0, 60),
        note("track_2", 0.3, 0.7, 84),
    ]))
    prediction = b0_highest.predict(notes)
    roles = {n["pitch"]: prediction[n["note_id"]]["role"] for n in notes}
    assert roles[60] == "ACCOMPANIMENT", "0.3s of 1.0s on top must not win the melody"
    assert roles[84] == "PRIMARY_MELODY"


def test_b0_split_bass_is_off_by_default():
    notes = prepare_notes(note_data([
        note("track_1", 0.0, 1.0, 72),
        note("track_1", 0.0, 1.0, 36),
    ]))
    assert b0_highest.predict(notes)[notes[0]["note_id"]]["role"] in {"PRIMARY_MELODY", "ACCOMPANIMENT"}
    lowest = min(notes, key=lambda n: n["pitch"])["note_id"]
    assert b0_highest.predict(notes)[lowest]["role"] == "ACCOMPANIMENT"
    assert b0_highest.predict(notes, split_bass=True)[lowest]["role"] == "BASS"


def test_b0_output_passes_schema_validation():
    data = note_data([note("track_1", 0.0, 1.0, 72), note("track_1", 0.0, 1.0, 60)])
    notes = prepare_notes(data)
    annotation = build_annotation("fixture", data, notes, b0_highest.predict(notes), "b0")
    validate_role_annotation(annotation)


# ------------------------------------------------------------------------ B1


def _b1_fixture() -> tuple[dict, list[dict]]:
    notes = [note("track_1", i * 0.5, 0.45, 72 + (i % 3)) for i in range(6)]
    notes += [note("track_2", i * 0.25, 0.2, 48 + (i % 4), voice="track_2_ch1") for i in range(12)]
    data = note_data(notes, duration=3.0)
    return data, prepare_notes(data)


def test_b1_is_deterministic():
    _, notes = _b1_fixture()
    assert b1_rules.predict(notes) == b1_rules.predict(notes)


def test_b1_scores_all_eight_roles_for_every_note():
    _, notes = _b1_fixture()
    for prediction in b1_rules.predict(notes).values():
        assert set(prediction["scores"]) == set(b1_rules.SUBSTANTIVE_ROLES) | {"AMBIGUOUS_NONE"}
        assert all(0.0 <= value <= 1.0 for value in prediction["scores"].values())


def test_b1_reports_ambiguous_none_when_the_top_two_are_close():
    """A margin wide enough to swallow any gap must force the ambiguous label."""
    _, notes = _b1_fixture()
    predictions = b1_rules.predict(notes, ambiguous_margin=1.0)
    assert {p["role"] for p in predictions.values()} == {"AMBIGUOUS_NONE"}


def test_b1_keeps_a_clear_winner_when_the_margin_is_tight():
    _, notes = _b1_fixture()
    predictions = b1_rules.predict(notes, ambiguous_margin=1e-9)
    assert "AMBIGUOUS_NONE" not in {p["role"] for p in predictions.values()}


def test_inner_voice_cannot_win_while_its_alternatives_apply():
    """Locks the 2026-08-12 ruling that INNER_VOICE is a residual class."""
    scores = {role: 0.0 for role in b1_rules.SUBSTANTIVE_ROLES}
    scores["INNER_VOICE"] = 5.0
    scores["ACCOMPANIMENT"] = 1.0
    capped = b1_rules._apply_inner_voice_residual(scores)
    assert capped["INNER_VOICE"] < capped["ACCOMPANIMENT"]

    scores = {role: -1.0 for role in b1_rules.SUBSTANTIVE_ROLES}
    scores["INNER_VOICE"] = 0.5
    survives = b1_rules._apply_inner_voice_residual(scores)
    assert survives["INNER_VOICE"] == 0.5, "with both alternatives inactive it must be reachable"


def test_b1_output_passes_schema_validation():
    data, notes = _b1_fixture()
    annotation = build_annotation("fixture", data, notes, b1_rules.predict(notes), "b1")
    validate_role_annotation(annotation)


def test_emit_refuses_an_annotation_that_would_not_validate():
    data, notes = _b1_fixture()
    annotation = build_annotation("fixture", data, notes, b1_rules.predict(notes), "b1")
    annotation["segments"][0]["voices"][0]["role"] = "NOT_A_ROLE"
    with pytest.raises(ValidationError):
        validated(annotation)


# ------------------------------------------------------------------- compare


def _annotation(voices: list[dict], duration: float = 4.0) -> dict:
    return {
        "schema_version": "1.0.0",
        "song_id": "fixture",
        "audio_path": "",
        "duration": duration,
        "segments": [{"segment_id": "seg_0001", "start": 0.0, "end": duration, "voices": voices}],
    }


def _entry(role: str, note_ids: list[str] | None = None, voice_id: str = "x") -> dict:
    entry = {"voice_id": voice_id, "track_id": "track_1", "role": role, "role_confidence": 1.0, "techniques": ["UNKNOWN"]}
    if note_ids is not None:
        entry["note_ids"] = note_ids
    return entry


def test_compare_reports_agreement_f1_and_every_disagreement():
    notes = prepare_notes(note_data([
        note("track_1", 0.0, 1.0, 72),
        note("track_1", 1.0, 1.0, 71),
        note("track_1", 2.0, 1.0, 60),
        note("track_1", 3.0, 1.0, 59),
    ]))
    ids = [n["note_id"] for n in notes]
    gold = _annotation([
        _entry("PRIMARY_MELODY", ids[:2]),
        _entry("ACCOMPANIMENT", ids[2:]),
    ])
    pred = _annotation([
        _entry("PRIMARY_MELODY", [ids[0], ids[2]]),
        _entry("ACCOMPANIMENT", [ids[1], ids[3]]),
    ])

    report = compare.compare(gold, pred, notes)
    assert report["notes_compared"] == 4
    assert report["agreement"] == 0.5
    # PRIMARY_MELODY: one hit, one miss, one false alarm -> P = R = F1 = 0.5.
    assert report["per_role"]["PRIMARY_MELODY"] == {
        "support_gold": 2.0, "precision": 0.5, "recall": 0.5, "f1": 0.5,
    }
    assert [row["pitch"] for row in report["disagreements"]] == ["B4", "C4"]
    assert [(row["gold"], row["pred"]) for row in report["disagreements"]] == [
        ("PRIMARY_MELODY", "ACCOMPANIMENT"),
        ("ACCOMPANIMENT", "PRIMARY_MELODY"),
    ]


def test_compare_aligns_a_voice_level_gold_with_a_note_level_prediction():
    """Human annotations carry voice_id only; predictions carry note_ids."""
    notes = prepare_notes(note_data([
        note("track_1", 0.0, 1.0, 72, voice="track_1_ch0"),
        note("track_1", 1.0, 1.0, 71, voice="track_1_ch0"),
        note("track_2", 0.0, 2.0, 48, voice="track_2_ch1"),
    ]))
    gold = _annotation([
        _entry("PRIMARY_MELODY", voice_id="track_1_ch0"),
        _entry("BASS", voice_id="track_2_ch1"),
    ])
    # Keyed by id, not by position: prepare_notes re-sorts, so zipping against
    # the input order would silently label the wrong notes.
    expected = {
        "track_1:0.0000:72": "PRIMARY_MELODY",
        "track_1:1.0000:71": "PRIMARY_MELODY",
        "track_2:0.0000:48": "BASS",
    }
    pred = _annotation([_entry(role, [nid]) for nid, role in expected.items()])

    report = compare.compare(gold, pred, notes)
    assert report["notes_compared"] == 3
    assert report["agreement"] == 1.0
    assert report["unresolved"] == {"gold": [], "pred": []}


def test_compare_reports_entries_it_could_not_resolve_instead_of_dropping_them():
    """Dropping them would inflate agreement on exactly the contested notes."""
    notes = prepare_notes(note_data([note("track_1", 0.0, 1.0, 72, voice="track_1_ch0")]))
    gold = _annotation([
        _entry("PRIMARY_MELODY", voice_id="track_1_ch0"),
        _entry("ACCOMPANIMENT", voice_id="piano_lower_1"),  # a hand, not a note-events voice
    ])
    pred = _annotation([
        _entry("PRIMARY_MELODY", [notes[0]["note_id"]]),
        _entry("BASS", ["track_9:99.0000:1"]),  # id of a note that does not exist
    ])

    report = compare.compare(gold, pred, notes)
    assert report["agreement"] == 1.0
    assert len(report["unresolved"]["gold"]) == 1
    assert "piano_lower_1" in report["unresolved"]["gold"][0]
    assert len(report["unresolved"]["pred"]) == 1
    assert "track_9:99.0000:1" in report["unresolved"]["pred"][0]
    assert "UNRESOLVED" in compare.render(report), "the report must surface them, not just carry them"


# ------------------------------------------------------ warm-up selection


def _warmup_module():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "select_warmup_segments", ROOT / "scripts/select_warmup_segments.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_hard_set_exclusion_reads_the_manifest_shape_that_exists():
    """Regression: the manifest keys its entries under 'samples'.

    Guessing 'rows' silently excluded nothing, so the Hard Set stayed in the
    warm-up list and the count printed a reassuring zero.
    """
    module = _warmup_module()
    excluded = module.hard_set_segment_ids()
    assert excluded, "no segment excluded; the manifest shape changed again"
    assert "Animenz_Melissa_钢之炼金术师_OP1_钢琴版_accomp_270.0_290.0" in excluded


def test_ingested_windows_are_excluded_via_their_merge_reports():
    """An ingested segment is renamed, so only its merge report identifies it.

    `warmup_001_pokemon_medley` bears no resemblance to the source segment_id,
    and without this the selector would keep recommending the window that was
    already ingested from it.
    """
    module = _warmup_module()
    taken = module.claimed_windows()
    assert taken, "no ingested window found; merge reports moved or changed shape"
    pokemon = [entry for entry in taken if "Gotta catch" in entry[0]]
    assert pokemon, "the ingested Pokemon window is not being excluded"
    assert all(entry[1] == 330.0 and entry[2] == 350.0 for entry in pokemon)


def test_paired_note_count_reports_both_hands():
    """A row counts one file; the segment is annotated as the merged pair."""
    module = _warmup_module()
    assert module.sibling_stem("piece_melody") == "piece_accomp"
    assert module.sibling_stem("piece_accomp") == "piece_melody"
    assert module.sibling_stem("piece_solo") is None


def test_warmup_rejects_near_empty_windows(capsys):
    """Lowest score alone surfaces 8-note windows, which teach nothing."""
    module = _warmup_module()
    assert module.main(["--top", "5"]) == 0
    printed = capsys.readouterr().out
    counts = [int(line.split()[1]) for line in printed.splitlines() if line.strip().startswith("音符")]
    assert counts, "no candidate printed"
    assert min(counts) >= 40, f"a window below the note floor was surfaced: {counts}"


# -------------------------------------------------------- import as a draft


def test_importing_a_prediction_makes_a_draft_and_leaves_the_source_alone(tmp_path, monkeypatch):
    import importlib.util

    spec = importlib.util.spec_from_file_location("app_for_import_test", ROOT / "apps/annotation_app.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "ANNOTATIONS_DIR", tmp_path / "annotations")

    data, notes = _b1_fixture()
    annotation = build_annotation("import_fixture", data, notes, b1_rules.predict(notes), "b1")
    annotation["annotation"]["status"] = "final"
    source = tmp_path / "silver.json"
    source.write_text(json.dumps(annotation, ensure_ascii=False), encoding="utf-8")

    target = module.import_as_draft(source)

    imported = json.loads(target.read_text(encoding="utf-8"))
    assert imported["annotation"]["status"] == "draft", "a prediction must never arrive as final"
    assert imported["imported_from"] == str(source)
    assert json.loads(source.read_text(encoding="utf-8"))["annotation"]["status"] == "final"
    assert target in module.annotation_files()
