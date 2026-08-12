from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from src.annotation.consistency import check_annotation_consistency
from src.annotation.storage import load_annotation, save_annotation_versioned
from src.schemas.constants import HANDOFF_TYPES, ROLES, TECHNIQUES
from src.ui.autosave import AutosaveSkipped, autosave_draft
from src.ui.consistency_view import explain
from src.ui.i18n import SUPPORTED_LANGS, load_locale, load_terms, t
from src.ui.terms import UNDEFINED_MARK, description, option_label

APP_PATH = ROOT / "apps/annotation_app.py"
EXAMPLE = ROOT / "data/examples/synthetic_role_annotation.json"


def _load_app_module():
    spec = importlib.util.spec_from_file_location("annotation_app_under_test", APP_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ------------------------------------------------------------------- i18n 3.6


def test_locale_key_sets_are_identical():
    catalogs = {lang: load_locale(lang) for lang in SUPPORTED_LANGS}
    zh_keys, en_keys = set(catalogs["zh"]), set(catalogs["en"])
    assert zh_keys - en_keys == set(), f"keys missing from en.json: {sorted(zh_keys - en_keys)}"
    assert en_keys - zh_keys == set(), f"keys missing from zh.json: {sorted(en_keys - zh_keys)}"


def test_no_locale_value_is_empty():
    for lang in SUPPORTED_LANGS:
        for key, value in load_locale(lang).items():
            assert value.strip(), f"{lang}.json has an empty value for {key}"


def test_t_interpolates_and_flags_missing_keys():
    assert t("wizard.progress", lang="en", done=2, total=7) == "Progress: 2 / 7 steps"
    assert t("wizard.progress", lang="zh", done=2, total=7).startswith("进度")
    missing = t("definitely.not.a.key", lang="en")
    assert missing.startswith("⟨") and "definitely.not.a.key" in missing


def test_consistency_codes_all_have_bilingual_copy():
    source = (ROOT / "src/annotation/consistency.py").read_text(encoding="utf-8")
    import re

    codes = set(re.findall(r'"code": "([A-Z_]+)"', source))
    assert codes, "no consistency codes found; did consistency.py change shape?"
    for lang in SUPPORTED_LANGS:
        catalog = load_locale(lang)
        for code in codes:
            assert f"consistency.{code}.msg" in catalog, f"{lang}: missing msg for {code}"
            assert f"consistency.{code}.fix" in catalog, f"{lang}: missing fix for {code}"


# ------------------------------------------------------------------ terms 3.4


def test_terms_cover_exactly_the_enums():
    terms = load_terms()
    expected = set(ROLES) | set(TECHNIQUES) | set(HANDOFF_TYPES)
    assert set(terms) == expected


def test_terms_have_labels_in_both_languages():
    for enum_id, entry in load_terms().items():
        for field in ("zh_label", "en_label", "zh_desc", "en_desc"):
            assert entry.get(field), f"{enum_id} missing {field}"


RULED_SOURCE = "ruled:project-decision-2026-08-12"

ALLOWED_DESC_SOURCES = {
    "extracted:notes/annotation_guideline.md",
    "extracted:notes/first_annotation_protocol.md",
    "drafted:standard-theory",
    "drafted:needs-project-decision",
    RULED_SOURCE,
}

# Settled on 2026-08-12. Kept as a literal so a silent revert shows up here.
RULED_TERMS = {
    "BROKEN_CHORD", "BASS_LINE", "COUNTERPOINT", "ORNAMENT_FIGURE",
    "FILL", "INNER_VOICE", "OTHER", "UNKNOWN",
}


def test_every_term_declares_a_known_provenance():
    for enum_id, entry in load_terms().items():
        source = entry.get("desc_source")
        assert source in ALLOWED_DESC_SOURCES, f"{enum_id} has desc_source={source!r}"


def test_every_term_now_has_a_real_description():
    for enum_id, entry in load_terms().items():
        for field in ("zh_desc", "en_desc"):
            assert entry[field] != UNDEFINED_MARK, f"{enum_id}.{field} still undefined"
        assert description(enum_id, "zh") is not None
        assert description(enum_id, "en") is not None


def test_extracted_definitions_really_appear_in_the_cited_document():
    """A definition claiming to be 'extracted' must be findable in its source.

    Without this, a tool-drafted definition could quietly acquire an
    authoritative provenance label.
    """
    for enum_id, entry in load_terms().items():
        source = entry["desc_source"]
        if not source.startswith("extracted:"):
            continue
        document = (ROOT / source.split(":", 1)[1]).read_text(encoding="utf-8")
        # The docs terminate definitions with varying punctuation.
        for field in ("zh_desc", "en_desc"):
            core = entry[field].rstrip("。；;. ")
            if core and core in document:
                break
        else:
            raise AssertionError(f"{enum_id}: neither description found in {source}")


def test_the_eight_ruled_terms_stay_ruled():
    """A ruling must not silently decay back into an open question."""
    terms = load_terms()
    ruled = {e for e, v in terms.items() if v["desc_source"].startswith("ruled:")}
    assert ruled == RULED_TERMS
    still_open = {e for e, v in terms.items() if v["desc_source"] == "drafted:needs-project-decision"}
    assert still_open == set(), f"these were ruled on but reverted: {sorted(still_open)}"


def test_ruled_descriptions_no_longer_hedge():
    """The old wording deferred the call; the settled wording must state it."""
    terms = load_terms()
    for enum_id in RULED_TERMS:
        assert "需项目裁定" not in terms[enum_id]["zh_desc"], f"{enum_id} zh_desc still defers the call"
        assert "needs a project ruling" not in terms[enum_id]["en_desc"], f"{enum_id} en_desc still defers the call"


def test_each_ruling_is_recorded_in_the_glossary_generator():
    """GLOSSARY_REVIEW.md must explain every ruling, not just flag it."""
    spec = importlib.util.spec_from_file_location(
        "build_glossary_review", ROOT / "scripts/build_glossary_review.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert set(module.RULINGS) == RULED_TERMS


def test_same_named_technique_and_role_pairs_state_they_are_not_linked():
    """The pairs are the whole reason the ruling was needed."""
    terms = load_terms()
    for technique, role in (
        ("BASS_LINE", "BASS"),
        ("COUNTERPOINT", "COUNTER_MELODY"),
        ("ORNAMENT_FIGURE", "ORNAMENT"),
        ("FILL", "FILL_TRANSITION"),
    ):
        zh = terms[technique]["zh_desc"]
        en = terms[technique]["en_desc"]
        assert role in zh and role in en, f"{technique} does not name its role counterpart"
        assert "不联动" in zh, f"{technique} zh_desc omits the not-linked rule"
        assert "not linked" in en, f"{technique} en_desc omits the not-linked rule"


def test_missing_description_still_degrades_gracefully(monkeypatch):
    """The [?] path must survive for any enum added without a definition."""
    import src.ui.terms as terms_module

    monkeypatch.setattr(
        terms_module, "load_terms",
        lambda: {"FUTURE_ENUM": {"zh_label": "x", "en_label": "x", "zh_desc": UNDEFINED_MARK, "en_desc": UNDEFINED_MARK}},
    )
    assert terms_module.description("FUTURE_ENUM", "zh") is None
    assert terms_module.undefined_ids(["FUTURE_ENUM"]) == ["FUTURE_ENUM"]


def test_option_label_keeps_the_enum_id_verbatim():
    assert option_label("ARPEGGIO", "zh") == "琶音 (ARPEGGIO)"
    assert "ARPEGGIO" in option_label("ARPEGGIO", "en")


def test_option_label_always_exposes_the_enum_id():
    """The annotator must always be able to see the value that reaches disk."""
    for enum_id in set(ROLES) | set(TECHNIQUES) | set(HANDOFF_TYPES):
        for lang in SUPPORTED_LANGS:
            assert enum_id in option_label(enum_id, lang)


def test_stored_annotation_contains_only_canonical_enum_ids():
    """Redline: translation never reaches the data layer."""
    data = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    assert data["annotation"]["status"] in {"draft", "review", "final"}
    for segment in data["segments"]:
        for voice in segment["voices"]:
            assert voice["role"] in ROLES
            for technique in voice["techniques"]:
                assert technique in TECHNIQUES
    for handoff in data.get("handoffs", []):
        assert handoff["handoff_type"] in HANDOFF_TYPES


def _guideline_label_bullets(heading: str) -> set[str]:
    """Enum ids bulleted directly under a heading, before any subsection."""
    import re

    text = (ROOT / "notes/annotation_guideline.md").read_text(encoding="utf-8")
    section = text.split(f"\n## {heading}\n", 1)[1]
    section = re.split(r"\n#{2,3} ", section, maxsplit=1)[0]
    return set(re.findall(r"^- `([A-Z_]+)`", section, flags=re.MULTILINE))


def test_guideline_role_list_matches_the_enum():
    """The guideline went stale once by drifting from constants.py."""
    assert _guideline_label_bullets("Role Labels") == set(ROLES)


def test_guideline_technique_list_matches_the_enum():
    """It previously listed REPEATED_PATTERN, ORNAMENTAL_FIGURE and friends."""
    assert _guideline_label_bullets("Technique Labels") == set(TECHNIQUES)


# ------------------------------------------------------ consistency view 4.5


def test_explain_translates_code_and_keeps_raw_detail():
    item = {"code": "NO_PRIMARY_NOT_MARKED", "message": "seg_0001 has no PRIMARY_MELODY"}
    zh = explain(item, lang="zh")
    en = explain(item, lang="en")
    assert zh["message"] != en["message"]
    assert zh["detail"] == en["detail"] == item["message"]
    assert zh["fix"] and en["fix"]


def test_explain_falls_back_for_unknown_code():
    result = explain({"code": "NOT_A_REAL_CODE", "message": "x"}, lang="en")
    assert "NOT_A_REAL_CODE" in result["message"]
    assert not result["message"].startswith("⟨")


# ------------------------------------------- rulings enforced in consistency


def _example_with_voice(**voice_overrides) -> dict:
    data = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    data["segments"][0]["voices"][0].update(voice_overrides)
    return data


def _codes(report: dict) -> set[str]:
    return {w["code"] for w in report["warnings"]} | {e["code"] for e in report["errors"]}


def test_other_without_notes_is_flagged():
    report = check_annotation_consistency(_example_with_voice(techniques=["OTHER"], notes=None))
    assert "TECHNIQUE_OTHER_WITHOUT_NOTES" in _codes(report)


def test_other_with_notes_is_accepted():
    report = check_annotation_consistency(
        _example_with_voice(techniques=["OTHER"], notes="right hand strums the chord like a guitar")
    )
    assert "TECHNIQUE_OTHER_WITHOUT_NOTES" not in _codes(report)


def test_whitespace_only_notes_do_not_satisfy_other():
    report = check_annotation_consistency(_example_with_voice(techniques=["OTHER"], notes="   \n"))
    assert "TECHNIQUE_OTHER_WITHOUT_NOTES" in _codes(report)


def test_unknown_alongside_a_recognised_technique_is_flagged():
    report = check_annotation_consistency(_example_with_voice(techniques=["ARPEGGIO", "UNKNOWN"]))
    assert "TECHNIQUE_UNKNOWN_NOT_EXCLUSIVE" in _codes(report)


def test_unknown_on_its_own_is_accepted():
    report = check_annotation_consistency(_example_with_voice(techniques=["UNKNOWN"], notes=None))
    assert "TECHNIQUE_UNKNOWN_NOT_EXCLUSIVE" not in _codes(report)


def test_the_two_rulings_are_warnings_not_errors():
    """They are annotation-quality rules; the draft must still be saveable."""
    report = check_annotation_consistency(
        _example_with_voice(techniques=["ARPEGGIO", "UNKNOWN", "OTHER"], notes=None)
    )
    assert {"TECHNIQUE_OTHER_WITHOUT_NOTES", "TECHNIQUE_UNKNOWN_NOT_EXCLUSIVE"} <= _codes(report)
    assert report["ok"], "a rule-of-thumb violation must not block saving a draft"


# ---------------------------------------------------------------- autosave 5.3


def test_autosave_writes_without_bumping_version_or_history(tmp_path):
    data = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    target = tmp_path / "song.role_annotation.json"

    save_annotation_versioned(data, target)
    version_after_explicit_save = load_annotation(target)["annotation"]["version"]

    for _ in range(3):
        autosave_draft(data, target)

    reloaded = load_annotation(target)
    assert reloaded["annotation"]["version"] == version_after_explicit_save
    assert not (tmp_path / "history").exists() or not list((tmp_path / "history").glob("*"))
    assert reloaded["annotation"]["updated_at"]


def test_autosave_refuses_an_invalid_draft(tmp_path):
    target = tmp_path / "bad.json"
    with pytest.raises(AutosaveSkipped):
        autosave_draft({"song_id": "x"}, target)
    assert not target.exists()


# ------------------------------------------------------- string scanner 3.2


def test_no_hardcoded_user_visible_strings_in_display_layer():
    import check_ui_strings

    violations = []
    for path in check_ui_strings.iter_files():
        violations.extend(check_ui_strings.scan_file(path))
    assert violations == [], "\n".join(str(v) for v in violations)


def test_scanner_catches_planted_violations(tmp_path):
    import check_ui_strings

    bad = tmp_path / "bad.py"
    bad.write_text(
        '"""Docstring with 中文 is fine."""\n'
        'import streamlit as st\n'
        'X = "纯中文"\n'
        'st.title("Hardcoded")\n'
        'Y = "中文"  # i18n-exempt\n'
        'st.caption(t("a.key"))\n',
        encoding="utf-8",
    )
    rules = {v.rule for v in check_ui_strings.scan_file(bad)}
    assert "non-ascii-literal" in rules
    assert "hardcoded-title-label" in rules
    lines = {v.line for v in check_ui_strings.scan_file(bad)}
    assert 1 not in lines, "docstring must be exempt"
    assert 5 not in lines, "# i18n-exempt must be honoured"
    assert 6 not in lines, "t() calls must not be flagged"


# ------------------------------------------------- empty state / app smoke 4.4


def test_app_handles_missing_annotations_directory(tmp_path, monkeypatch):
    module = _load_app_module()
    monkeypatch.setattr(module, "ANNOTATIONS_DIR", tmp_path / "nope")
    assert module.has_real_annotations() is False
    assert module.load_note_events_for_song("whatever") is None
    files = module.annotation_files()
    assert all(isinstance(p, Path) for p in files)


def _widget(group, label):
    for element in group:
        if element.label == label:
            return element
    raise AssertionError(f"widget {label!r} not found among {[e.label for e in group]}")


@pytest.fixture
def scratch_draft():
    """Remove any draft the wizard autosaves into the annotations directory."""
    song_id = "pytest_tmp_draft"
    created = ROOT / f"data/hard_set/annotations/{song_id}.role_annotation.json"
    yield song_id
    created.unlink(missing_ok=True)


def _new_draft_app(tmp_path, monkeypatch, song_id):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_file(str(APP_PATH), default_timeout=60)
    app.session_state["lang"] = "en"
    app.session_state["quickstart_dismissed"] = True
    app.run()
    _widget(app.selectbox, "Segment").select("__NEW_DRAFT__").run()
    _widget(app.text_input, "Segment ID").set_value(song_id).run()
    return app


def test_new_draft_song_id_follows_the_segment_id_field(scratch_draft, tmp_path, monkeypatch):
    """Regression: song_id must not stay 'new_song' while the file is named otherwise.

    note_events are looked up by song_id, so a desync silently loses the MIDI.
    """
    app = _new_draft_app(tmp_path, monkeypatch, scratch_draft)
    assert app.session_state["work"]["song_id"] == scratch_draft


def test_autosaving_a_new_draft_does_not_reset_the_selection(scratch_draft, tmp_path, monkeypatch):
    """Regression: autosave adds a file, changing the Segment selectbox options.

    Without a stable widget key the selection snapped back to the read-only
    example and the annotator lost their place mid-session.
    """
    app = _new_draft_app(tmp_path, monkeypatch, scratch_draft)
    _widget(app.selectbox, "Jump to step").select("voices").run()
    _widget(app.button, "Add track").click().run()
    _widget(app.button, "Add voice stream").click().run()

    assert app.session_state["song_choice"] == "__NEW_DRAFT__"
    assert app.session_state["step_index"] == 2
    assert app.session_state["work"]["voice_streams"], "voice stream was lost"
    assert not app.exception, [str(e) for e in app.exception]


# ------------------------------------------- step 4 usability regressions


def test_example_is_not_the_default_selection():
    """The read-only example sorted first, so the app opened onto dead controls."""
    module = _load_app_module()
    files = module.annotation_files()
    if len(files) < 2:
        pytest.skip("needs at least one real draft alongside the example")
    assert files[0] != module.EXAMPLE, "app would open on the read-only example"
    assert module.EXAMPLE in files, "the example must still be reachable"


def test_saving_a_window_writes_one_segment_holding_every_voice(scratch_draft, tmp_path, monkeypatch):
    """Regression: the annotator produced one single-voice segment per click.

    Staging and committing were separate buttons, so committing after each
    voice split one time window across several segments. There is now a single
    save, and it must carry all of the window's voices.
    """
    app = _new_draft_app(tmp_path, monkeypatch, scratch_draft)
    _widget(app.selectbox, "Jump to step").select("voices").run()
    _widget(app.button, "Add track").click().run()
    for voice_id in ("piano_upper_1", "piano_lower_1"):
        _widget(app.text_input, "New voice_id").set_value(voice_id).run()
        _widget(app.button, "Add voice stream").click().run()
    assert len(app.session_state["work"]["voice_streams"]) == 2

    _widget(app.selectbox, "Jump to step").select("annotate").run()
    app.session_state["an_role_piano_upper_1"] = "PRIMARY_MELODY"
    app.session_state["an_role_piano_lower_1"] = "ACCOMPANIMENT"
    app.run()
    _widget(app.button, "Save this window (writes every voice at once)").click().run()

    segments = app.session_state["work"]["segments"]
    assert len(segments) == 1, f"one save must mean one segment, got {len(segments)}"
    assert [v["voice_id"] for v in segments[0]["voices"]] == ["piano_upper_1", "piano_lower_1"]
    assert [v["role"] for v in segments[0]["voices"]] == ["PRIMARY_MELODY", "ACCOMPANIMENT"]
    assert not app.exception, [str(e) for e in app.exception]


def test_an_excluded_voice_is_left_out_of_the_segment(scratch_draft, tmp_path, monkeypatch):
    """Not every stream sounds in every window; unticking must drop it."""
    app = _new_draft_app(tmp_path, monkeypatch, scratch_draft)
    _widget(app.selectbox, "Jump to step").select("voices").run()
    _widget(app.button, "Add track").click().run()
    for voice_id in ("piano_upper_1", "piano_inner_1"):
        _widget(app.text_input, "New voice_id").set_value(voice_id).run()
        _widget(app.button, "Add voice stream").click().run()

    _widget(app.selectbox, "Jump to step").select("annotate").run()
    app.session_state["an_inc_piano_inner_1"] = False
    app.run()
    _widget(app.button, "Save this window (writes every voice at once)").click().run()

    voices = app.session_state["work"]["segments"][0]["voices"]
    assert [v["voice_id"] for v in voices] == ["piano_upper_1"]


def test_unknown_is_dropped_when_a_real_technique_is_chosen():
    """The exclusivity ruling is applied before the value reaches the segment."""
    module = _load_app_module()
    assert module.effective_techniques(["UNKNOWN", "ARPEGGIO"]) == ["ARPEGGIO"]
    assert module.effective_techniques(["ARPEGGIO", "SCALE_RUN"]) == ["ARPEGGIO", "SCALE_RUN"]
    assert module.effective_techniques(["UNKNOWN"]) == ["UNKNOWN"]
    assert module.effective_techniques([]) == ["UNKNOWN"], "an empty choice means 'could not tell'"


def test_a_window_past_the_audio_is_reported():
    """Nothing caught the 23s window on a 20s clip: the schema bounds neither end."""
    data = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    data["duration"] = 20.0
    data["segments"][0]["start"] = 0.0
    data["segments"][0]["end"] = 23.0
    report = check_annotation_consistency(data)
    assert "SEGMENT_BEYOND_DURATION" in _codes(report)


def test_a_window_inside_the_audio_is_not_reported():
    data = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    data["duration"] = 20.0
    data["segments"][0]["start"] = 0.0
    data["segments"][0]["end"] = 20.0
    assert "SEGMENT_BEYOND_DURATION" not in _codes(check_annotation_consistency(data))


@pytest.mark.parametrize("lang", SUPPORTED_LANGS)
def test_app_runs_without_exception_in_each_language(lang, tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_file(str(APP_PATH), default_timeout=60)
    app.session_state["lang"] = lang
    app.run()
    assert not app.exception, [str(e) for e in app.exception]

    # The app must actually have rendered, in the requested language.
    titles = [element.value for element in app.title]
    assert titles == [t("app.title", lang=lang)]
