from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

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


ALLOWED_DESC_SOURCES = {
    "extracted:notes/annotation_guideline.md",
    "extracted:notes/first_annotation_protocol.md",
    "drafted:standard-theory",
    "drafted:needs-project-decision",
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


def test_terms_needing_a_project_decision_say_so_in_both_languages():
    terms = load_terms()
    needing = {e for e, v in terms.items() if v["desc_source"] == "drafted:needs-project-decision"}
    assert needing == {
        "BROKEN_CHORD", "BASS_LINE", "COUNTERPOINT", "ORNAMENT_FIGURE",
        "FILL", "INNER_VOICE", "OTHER", "UNKNOWN",
    }
    # OTHER/UNKNOWN are policy questions phrased as a contrast, not a boundary.
    for enum_id in needing - {"OTHER", "UNKNOWN"}:
        assert "裁定" in terms[enum_id]["zh_desc"], f"{enum_id} zh_desc hides the open question"
        assert "ruling" in terms[enum_id]["en_desc"], f"{enum_id} en_desc hides the open question"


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
