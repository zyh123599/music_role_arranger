from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.annotation.consistency import check_annotation_consistency
from src.annotation.storage import empty_annotation, load_annotation, save_annotation_versioned
from src.media.midi_parser import parse_midi
from src.schemas.constants import HANDOFF_TYPES, ROLES, TECHNIQUES
from src.ui import wizard
from src.ui.audio_preview import preview_wav
from src.ui.autosave import AutosaveSkipped, autosave_draft
from src.ui.consistency_view import explain_report
from src.ui.i18n import DEFAULT_LANG, SUPPORTED_LANGS, t
from src.ui.prefs import load_prefs, save_prefs
from src.ui.terms import help_text, option_label

try:
    import streamlit as st
except ModuleNotFoundError as exc:  # pragma: no cover - exercised by direct app launch
    raise SystemExit("Streamlit is not installed. Install it in an isolated env, then run: streamlit run apps/annotation_app.py") from exc


DATA_ROOT = ROOT / "data/hard_set"
ANNOTATIONS_DIR = DATA_ROOT / "annotations"
EXAMPLE = ROOT / "data/examples/synthetic_role_annotation.json"
EXAMPLE_MIDI = ROOT / "data/examples/synthetic_example.mid"

NEW_DRAFT = "__NEW_DRAFT__"
WINDOW_UNITS = {"half_bar": 1.0, "one_bar": 2.0, "two_bars": 4.0, "free": 5.0}


# ---------------------------------------------------------------- data access


def annotation_files() -> list[Path]:
    files = sorted(ANNOTATIONS_DIR.glob("*.json")) if ANNOTATIONS_DIR.is_dir() else []
    if EXAMPLE.exists():
        files.insert(0, EXAMPLE)
    return files


def has_real_annotations() -> bool:
    return bool(sorted(ANNOTATIONS_DIR.glob("*.json"))) if ANNOTATIONS_DIR.is_dir() else False


def manifest_files() -> list[Path]:
    manifests = DATA_ROOT / "manifests"
    return sorted(manifests.glob("*.json")) if manifests.is_dir() else []


def load_note_events_for_song(song_id: str) -> dict | None:
    directory = DATA_ROOT / "note_events" / song_id
    if not directory.is_dir():
        return None
    candidates = sorted(directory.glob("*.note_events.json"))
    if not candidates:
        return None
    with candidates[0].open("r", encoding="utf-8") as f:
        return json.load(f)


def example_note_data() -> dict | None:
    if not EXAMPLE_MIDI.is_file():
        return None
    try:
        return parse_midi(EXAMPLE_MIDI, song_id="synthetic_example_001")
    except Exception:
        return None


def segment_midi_path(song_id: str) -> Path:
    return DATA_ROOT / "midi" / song_id / f"{song_id}.mid"


def notes_in_range(note_data: dict | None, start: float, end: float, enabled_tracks: list[str]) -> list[dict]:
    if not note_data:
        return []
    rows = []
    enabled = set(enabled_tracks)
    for note in note_data.get("note_events", []):
        note_start = float(note.get("onset", 0.0))
        note_end = note_start + float(note.get("duration", 0.0))
        if enabled and note.get("track_id") not in enabled:
            continue
        if max(start, note_start) < min(end, note_end):
            rows.append(note)
    return rows[:500]


def piano_roll(notes: list[dict]) -> None:
    if not notes:
        st.caption(t("wizard.step.listen.no_notes_in_range"))
        return
    pitches = [int(n["pitch"]) for n in notes]
    st.caption(t("wizard.step.listen.pitch_range", low=min(pitches), high=max(pitches), count=len(notes)))
    st.scatter_chart(
        [
            {"onset": float(n["onset"]), "pitch": int(n["pitch"]), "track": n.get("track_id", "")}
            for n in notes
        ],
        x="onset",
        y="pitch",
        color="track",
    )


def timeline_rows(data: dict) -> list[dict]:
    rows = []
    for seg in data.get("segments", []):
        for voice in seg.get("voices", []):
            rows.append({
                "segment": seg["segment_id"],
                "start": seg["start"],
                "end": seg["end"],
                "voice": voice["voice_id"],
                "track": voice["track_id"],
                "role": voice["role"],
                "techniques": ", ".join(voice.get("techniques", [])),
                "confidence": voice.get("role_confidence"),
            })
    return rows


# ------------------------------------------------------------------ app state


def init_language() -> None:
    if "lang" in st.session_state:
        return
    try:
        query_lang = st.query_params.get("lang")
    except Exception:
        query_lang = None
    pref_lang = load_prefs().get("lang")
    for candidate in (query_lang, pref_lang):
        if candidate in SUPPORTED_LANGS:
            st.session_state["lang"] = candidate
            break
    else:
        st.session_state["lang"] = DEFAULT_LANG
    _sync_language()


def _sync_language() -> None:
    lang = st.session_state["lang"]
    try:
        st.query_params["lang"] = lang
    except Exception:
        pass
    save_prefs(lang=lang)


def load_working_copy(selected: str, ann_path: Path, new_song_id: str) -> dict:
    """Keep the in-progress annotation in session_state so edits survive reruns.

    Streamlit reruns the script on every widget interaction. Reading the file
    each time would silently drop anything added since the last save.
    """
    if st.session_state.get("loaded_key") != selected:
        if selected == NEW_DRAFT:
            st.session_state["work"] = empty_annotation(new_song_id)
        else:
            st.session_state["work"] = load_annotation(ann_path)
        st.session_state["loaded_key"] = selected
        st.session_state["pending_voices"] = []
        st.session_state["saved_once"] = False
        st.session_state["autosave_fingerprint"] = None
        st.session_state["autosave_time"] = None
        st.session_state["step_index"] = 0
    return st.session_state["work"]


def fingerprint(data: dict) -> str:
    """Hash the annotation ignoring the field autosave itself rewrites."""
    clone = json.loads(json.dumps(data))
    clone.get("annotation", {}).pop("updated_at", None)
    return json.dumps(clone, sort_keys=True, ensure_ascii=False)


def maybe_autosave(data: dict, ann_path: Path, read_only: bool) -> None:
    if read_only:
        st.session_state["autosave_status"] = t("autosave.readonly")
        return
    worth_saving = bool(data.get("song_id")) and (data.get("segments") or data.get("voice_streams"))
    if not worth_saving:
        st.session_state["autosave_status"] = t("autosave.never")
        return
    current = fingerprint(data)
    if current == st.session_state.get("autosave_fingerprint"):
        saved_at = st.session_state.get("autosave_time")
        st.session_state["autosave_status"] = (
            t("autosave.saved_at", time=saved_at) if saved_at else t("autosave.never")
        )
        return
    try:
        saved_at = autosave_draft(data, ann_path)
    except AutosaveSkipped:
        st.session_state["autosave_status"] = t("autosave.invalid")
        return
    st.session_state["autosave_fingerprint"] = current
    st.session_state["autosave_time"] = saved_at
    st.session_state["autosave_status"] = t("autosave.saved_at", time=saved_at)


# --------------------------------------------------------------------- panels


def render_empty_state() -> None:
    st.warning(t("empty.title"))
    st.markdown(t("empty.body", path=ANNOTATIONS_DIR.relative_to(ROOT)))
    if st.button(t("empty.create_button")):
        ANNOTATIONS_DIR.mkdir(parents=True, exist_ok=True)
        st.success(t("empty.created", path=ANNOTATIONS_DIR.relative_to(ROOT)))
        st.rerun()


def render_quickstart() -> None:
    st.header(t("quickstart.title"))
    st.markdown(t("quickstart.intro"))
    for index in range(1, 5):
        st.subheader(t(f"quickstart.step{index}.title"))
        st.markdown(t(f"quickstart.step{index}.body"))
    st.info(t("quickstart.example_notice"))

    if EXAMPLE.exists():
        example = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        audio = ROOT / example.get("audio_path", "")
        if audio.is_file():
            st.audio(str(audio))
        st.dataframe(timeline_rows(example), use_container_width=True)
        piano_roll(notes_in_range(example_note_data(), 0.0, float(example.get("duration", 8.0)), []))

    if st.button(t("quickstart.dismiss")):
        st.session_state["quickstart_dismissed"] = True
        save_prefs(quickstart_dismissed=True)
        st.rerun()


def render_audio(data: dict) -> bool:
    audio_path = data.get("audio_path", "")
    if audio_path and (ROOT / audio_path).is_file():
        st.audio(str(ROOT / audio_path))
        return True
    midi = segment_midi_path(data.get("song_id", ""))
    if midi.is_file():
        result = preview_wav(midi)
        if result["available"]:
            st.audio(result["wav_path"])
            return True
        if result["reason"] == "missing_deps":
            st.info(t("audio.missing_deps"))
        else:
            st.warning(t("audio.render_failed", reason=result["reason"]))
        return False
    st.info(t("wizard.step.listen.no_audio"))
    return False


# ---------------------------------------------------------------------- steps


def step_select(data: dict, ctx: dict) -> None:
    st.subheader(t("wizard.step.select.title"))
    st.markdown(t("wizard.step.select.body"))
    if data.get("song_id"):
        st.markdown(t("wizard.step.select.current", song_id=data["song_id"], duration=data.get("duration", 0)))


def step_listen(data: dict, ctx: dict) -> None:
    st.subheader(t("wizard.step.listen.title"))
    st.markdown(t("wizard.step.listen.body"))
    render_audio(data)

    note_data = ctx.get("note_data")
    if not note_data:
        st.info(t("wizard.step.listen.no_notes"))
        return

    st.caption(t("wizard.step.listen.note_count", count=len(note_data.get("note_events", []))))
    track_ids = [track["track_id"] for track in note_data.get("tracks", [])]
    enabled = st.multiselect(t("wizard.step.listen.track_filter"), track_ids, default=track_ids)
    columns = st.columns(2)
    duration = float(note_data.get("duration") or 8.0)
    view_start = columns[0].number_input(t("wizard.step.listen.view_start"), min_value=0.0, value=0.0, step=0.5)
    view_end = columns[1].number_input(
        t("wizard.step.listen.view_end"), min_value=view_start + 0.1, value=min(duration, view_start + 8.0), step=0.5
    )
    piano_roll(notes_in_range(note_data, view_start, view_end, enabled))


def step_voices(data: dict, ctx: dict) -> None:
    st.subheader(t("wizard.step.voices.title"))
    st.markdown(t("wizard.step.voices.body"))
    read_only = ctx["read_only"]

    st.markdown(f"**{t('wizard.step.voices.tracks')}**")
    columns = st.columns(3)
    new_track = columns[0].text_input(t("wizard.step.voices.new_track"), "piano")
    new_inst = columns[1].text_input(t("wizard.step.voices.instrument"), "piano")
    if columns[2].button(t("wizard.step.voices.add_track"), disabled=read_only):
        if new_track and not any(track["track_id"] == new_track for track in data.setdefault("tracks", [])):
            data["tracks"].append({"track_id": new_track, "name": new_track, "instrument": new_inst, "source_type": "manual"})
            st.rerun()
    st.dataframe(data.get("tracks", []), use_container_width=True)

    st.markdown(f"**{t('wizard.step.voices.streams')}**")
    track_ids = [track["track_id"] for track in data.get("tracks", [])]
    if not track_ids:
        st.info(t("wizard.step.voices.need_track_first"))
        return
    columns = st.columns(3)
    new_voice = columns[0].text_input(t("wizard.step.voices.new_voice"), "piano_upper_1")
    voice_track = columns[1].selectbox(t("wizard.step.voices.voice_track"), track_ids)
    if columns[2].button(t("wizard.step.voices.add_voice"), disabled=read_only):
        if new_voice and not any(v["voice_id"] == new_voice for v in data.setdefault("voice_streams", [])):
            data["voice_streams"].append({"voice_id": new_voice, "track_id": voice_track, "start": None, "end": None, "description": ""})
            st.rerun()
    st.dataframe(data.get("voice_streams", []), use_container_width=True)


def step_annotate(data: dict, ctx: dict) -> None:
    st.subheader(t("wizard.step.annotate.title"))
    st.markdown(t("wizard.step.annotate.body"))
    read_only = ctx["read_only"]

    st.markdown(f"**{t('wizard.step.annotate.window')}**")
    columns = st.columns(4)
    start = columns[0].number_input(t("wizard.step.annotate.start"), min_value=0.0, value=0.0, step=0.5, key="win_start")
    lang = ctx["lang"]
    unit = columns[1].selectbox(
        t("wizard.step.annotate.unit"), list(WINDOW_UNITS), key="win_unit",
        format_func=lambda u, _lang=lang: t(f"unit.{u}", lang=_lang),
    )
    end = columns[2].number_input(
        t("wizard.step.annotate.end"), min_value=start + 0.1, value=start + WINDOW_UNITS[unit], step=0.5, key="win_end"
    )
    section = columns[3].text_input(t("wizard.step.annotate.section"), "unknown", key="win_section")
    no_unique = st.checkbox(t("wizard.step.annotate.no_unique"), key="win_no_unique")

    note_data = ctx.get("note_data")
    track_ids = [track["track_id"] for track in note_data.get("tracks", [])] if note_data else []
    piano_roll(notes_in_range(note_data, start, end, track_ids))

    st.markdown(f"**{t('wizard.step.annotate.add_voice')}**")
    voice_ids = [voice["voice_id"] for voice in data.get("voice_streams", [])]
    if not voice_ids:
        st.info(t("wizard.step.annotate.no_voice_selected"))
        return

    columns = st.columns(3)
    chosen_voice = columns[0].selectbox(t("wizard.step.annotate.voice"), voice_ids)
    role = columns[1].selectbox(
        t("wizard.step.annotate.role"), ROLES,
        format_func=lambda e, _lang=lang: option_label(e, _lang),
        help=f"{t('wizard.step.annotate.role_help')}\n\n{help_text(ROLES, lang)}",
    )
    theme_id = columns[2].text_input(t("wizard.step.annotate.theme"), "", help=t("wizard.step.annotate.theme_help"))
    techniques = st.multiselect(
        t("wizard.step.annotate.techniques"), TECHNIQUES, default=["UNKNOWN"],
        format_func=lambda e, _lang=lang: option_label(e, _lang),
        help=f"{t('wizard.step.annotate.techniques_help')}\n\n{help_text(TECHNIQUES, lang)}",
    )
    columns = st.columns(4)
    confidence = columns[0].slider(t("wizard.step.annotate.confidence"), 0.0, 1.0, 0.75, 0.01)
    shared_primary = columns[1].checkbox(t("wizard.step.annotate.shared_primary"))
    temp_crossing = columns[2].checkbox(t("wizard.step.annotate.temp_crossing"), help=t("wizard.step.annotate.temp_crossing_help"))
    ambiguous = columns[3].checkbox(t("wizard.step.annotate.ambiguous"))
    seg_notes = st.text_area(t("wizard.step.annotate.notes"), "")

    if st.button(t("wizard.step.annotate.stage"), disabled=read_only):
        track_id = next((v["track_id"] for v in data.get("voice_streams", []) if v["voice_id"] == chosen_voice), "")
        st.session_state.setdefault("pending_voices", []).append({
            "voice_id": chosen_voice,
            "track_id": track_id,
            "role": role,
            "role_confidence": confidence,
            "candidate_roles": [],
            "techniques": techniques,
            "theme_id": theme_id or None,
            "shared_primary": shared_primary,
            "temporary_register_crossing": temp_crossing,
            "ambiguous": ambiguous,
            "notes": seg_notes or None,
        })
        st.rerun()

    pending = st.session_state.setdefault("pending_voices", [])
    st.caption(t("wizard.step.annotate.staged_count", count=len(pending)))
    if pending:
        st.dataframe(
            [
                {
                    "voice": p["voice_id"],
                    "role": p["role"],
                    "techniques": ", ".join(p["techniques"]),
                    "theme": p["theme_id"],
                    "confidence": p["role_confidence"],
                }
                for p in pending
            ],
            use_container_width=True,
        )
    columns = st.columns(2)
    if columns[0].button(t("wizard.step.annotate.commit"), disabled=read_only or not pending):
        seg_id = f"seg_{len(data.setdefault('segments', [])) + 1:04d}"
        data["segments"].append({
            "segment_id": seg_id,
            "start": start,
            "end": end,
            "section": section,
            "no_unique_primary": no_unique,
            "voices": list(pending),
        })
        st.session_state["pending_voices"] = []
        st.rerun()
    if columns[1].button(t("wizard.step.annotate.clear"), disabled=read_only or not pending):
        st.session_state["pending_voices"] = []
        st.rerun()

    st.markdown(f"**{t('wizard.step.annotate.committed')}**")
    segments = data.get("segments", [])
    if not segments:
        st.caption(t("wizard.step.annotate.no_segments"))
        return
    delete_index = None
    for index, segment in enumerate(segments):
        columns = st.columns([6, 1])
        summary = ", ".join(f"{v['voice_id']}:{v['role']}" for v in segment.get("voices", []))
        columns[0].write(
            t(
                "wizard.step.annotate.seg_summary",
                seg_id=segment["segment_id"],
                start=segment["start"],
                end=segment["end"],
                n=len(segment.get("voices", [])),
            )
            + f" | {summary}"
        )
        if columns[1].button(t("wizard.step.annotate.delete"), key=f"del_seg_{index}", disabled=read_only):
            delete_index = index
    if delete_index is not None:
        segments.pop(delete_index)
        st.rerun()
    st.dataframe(timeline_rows(data), use_container_width=True)


def step_handoff(data: dict, ctx: dict) -> None:
    st.subheader(t("wizard.step.handoff.title"))
    st.markdown(t("wizard.step.handoff.body"))
    read_only = ctx["read_only"]

    voice_ids = [voice["voice_id"] for voice in data.get("voice_streams", [])]
    if len(voice_ids) < 2:
        st.info(t("wizard.step.handoff.need_voices"))
        return

    columns = st.columns(3)
    source = columns[0].selectbox(t("wizard.step.handoff.source"), voice_ids, key="handoff_source")
    target = columns[1].selectbox(t("wizard.step.handoff.target"), voice_ids, key="handoff_target")
    handoff_start = columns[2].number_input(t("wizard.step.handoff.start"), min_value=0.0, value=0.0, step=0.5)
    columns = st.columns(3)
    lang = ctx["lang"]
    handoff_type = columns[0].selectbox(
        t("wizard.step.handoff.type"), HANDOFF_TYPES,
        format_func=lambda e, _lang=lang: option_label(e, _lang),
        help=help_text(HANDOFF_TYPES, lang),
    )
    handoff_theme = columns[1].text_input(t("wizard.step.handoff.theme"), "")
    handoff_confidence = columns[2].slider(t("wizard.step.handoff.confidence"), 0.0, 1.0, 0.7, 0.01)

    if st.button(t("wizard.step.handoff.add"), disabled=read_only):
        data.setdefault("handoffs", []).append({
            "source_voice": source,
            "target_voice": target,
            "start_time": handoff_start,
            "handoff_type": handoff_type,
            "theme_id": handoff_theme or None,
            "confidence": handoff_confidence,
            "notes": None,
        })
        st.rerun()

    if data.get("handoffs"):
        st.dataframe(data["handoffs"], use_container_width=True)
    else:
        st.caption(t("wizard.step.handoff.none"))


def step_check(data: dict, ctx: dict) -> None:
    st.subheader(t("wizard.step.check.title"))
    st.markdown(t("wizard.step.check.body"))

    gold_mode = st.checkbox(t("wizard.step.check.gold_mode"))
    raw = check_annotation_consistency(data, gold=True) if gold_mode else ctx["report"]
    report = explain_report(raw)
    if not report["errors"]:
        st.success(t("wizard.step.check.pass"))
    else:
        st.error(t("wizard.step.check.errors", count=len(report["errors"])))
        for item in report["errors"]:
            st.markdown(f"**{item['message']}**")
            st.markdown(f"{t('wizard.step.check.fix')}: {item['fix']}")
            with st.expander(t("wizard.step.check.detail")):
                st.code(f"{item['code']}: {item['detail']}")

    if report["warnings"]:
        st.warning(t("wizard.step.check.warnings", count=len(report["warnings"])))
        for item in report["warnings"]:
            st.markdown(f"**{item['message']}**")
            st.markdown(f"{t('wizard.step.check.fix')}: {item['fix']}")
            with st.expander(t("wizard.step.check.detail")):
                st.code(f"{item['code']}: {item['detail']}")
    else:
        st.caption(t("wizard.step.check.no_warnings"))


def step_save(data: dict, ctx: dict) -> None:
    st.subheader(t("wizard.step.save.title"))
    st.markdown(t("wizard.step.save.body"))
    read_only = ctx["read_only"]
    ann_path = ctx["ann_path"]

    if ctx["report"].get("errors"):
        st.warning(t("wizard.step.save.blocked"))
    st.caption(t("wizard.step.save.status_hint"))

    out_path = st.text_input(t("wizard.step.save.path"), str(ann_path.relative_to(ROOT)) if ann_path.is_relative_to(ROOT) else str(ann_path))
    if st.button(t("wizard.step.save.button"), disabled=read_only):
        saved = save_annotation_versioned(data, ROOT / out_path)
        st.session_state["saved_once"] = True
        st.success(t("wizard.step.save.saved", path=saved, version=data.get("annotation", {}).get("version")))

    st.download_button(
        t("wizard.step.save.download"),
        json.dumps(data, indent=2, ensure_ascii=False),
        file_name=f"{data['song_id']}.role_annotation.json",
    )


STEP_RENDERERS = {
    "select": step_select,
    "listen": step_listen,
    "voices": step_voices,
    "annotate": step_annotate,
    "handoff": step_handoff,
    "check": step_check,
    "save": step_save,
}


# ----------------------------------------------------------------------- main


def render_sidebar(data: dict, lang: str) -> None:
    with st.sidebar:
        # format_func closures bind the language explicitly: Streamlit (and
        # AppTest) may call them outside the script run, where the ambient
        # session state is not available.
        st.selectbox(
            t("app.lang_label"), list(SUPPORTED_LANGS), key="lang",
            format_func=lambda code, _lang=lang: t(f"app.lang.{code}", lang=_lang),
            on_change=_sync_language,
        )
        st.caption(st.session_state.get("autosave_status", t("autosave.never")))

        with st.expander(t("sidebar.metadata"), expanded=True):
            # song_id is derived: for a new draft it comes from the Segment ID
            # field, otherwise from the file. Editing it here would desync the
            # file name and the note_events lookup, which is keyed by song_id.
            st.text_input(t("sidebar.field.song_id"), data.get("song_id", ""), disabled=True)
            data["annotation"]["annotator"] = st.text_input(
                t("sidebar.field.annotator"), data["annotation"].get("annotator") or load_prefs().get("annotator", "")
            )
            if data["annotation"]["annotator"]:
                save_prefs(annotator=data["annotation"]["annotator"])
            status_values = ["draft", "review", "final"]
            current = data["annotation"].get("status", "draft")
            data["annotation"]["status"] = st.selectbox(
                t("sidebar.field.status"), status_values,
                index=status_values.index(current) if current in status_values else 0,
            )

        with st.expander(t("sidebar.advanced")):
            data["title"] = st.text_input(t("sidebar.field.title"), data.get("title") or "")
            data["audio_path"] = st.text_input(t("sidebar.field.audio_path"), data.get("audio_path", ""))
            data["duration"] = st.number_input(t("sidebar.field.duration"), value=float(data.get("duration") or 0.0), min_value=0.0)
            data["tempo"] = st.number_input(t("sidebar.field.tempo"), value=float(data.get("tempo") or 0.0), min_value=0.0)
            data["time_signature"] = st.text_input(t("sidebar.field.time_signature"), data.get("time_signature") or "4/4")

        with st.expander(t("sidebar.manifests")):
            manifests = manifest_files()
            if not manifests:
                st.write(t("sidebar.no_manifests"))
            else:
                choice = st.selectbox(t("sidebar.manifest_select"), [""] + [str(p.relative_to(ROOT)) for p in manifests])
                if choice:
                    manifest = json.loads((ROOT / choice).read_text(encoding="utf-8"))
                    st.json({key: manifest.get(key) for key in ("song_id", "media_type", "duration", "preview_audio")})

        if st.button(t("quickstart.reopen")):
            st.session_state["quickstart_dismissed"] = False
            save_prefs(quickstart_dismissed=False)
            st.rerun()


def render_stepper(data: dict, ctx: dict) -> str:
    lang = ctx["lang"]
    status = wizard.step_status(data, ctx)
    total = len(wizard.STEP_IDS)
    done = wizard.completed_count(status)
    st.progress(wizard.progress_fraction(status), text=t("wizard.progress", done=done, total=total))

    index = st.session_state.get("step_index", 0)

    def _label(step_id: str, _lang: str = lang) -> str:
        mark = t("wizard.step_done", lang=_lang) if status[step_id] else t("wizard.step_todo", lang=_lang)
        return f"{wizard.STEP_IDS.index(step_id) + 1}. {wizard.step_name(step_id, _lang)} [{mark}]"

    columns = st.columns([1, 3, 1])
    if columns[0].button(t("wizard.prev"), disabled=index == 0):
        st.session_state["step_index"] = max(0, index - 1)
        st.rerun()
    jumped = columns[1].selectbox(t("wizard.jump"), wizard.STEP_IDS, index=index, format_func=_label)
    if wizard.STEP_IDS.index(jumped) != index:
        st.session_state["step_index"] = wizard.STEP_IDS.index(jumped)
        st.rerun()
    if columns[2].button(t("wizard.next"), disabled=index >= total - 1):
        st.session_state["step_index"] = min(total - 1, index + 1)
        st.rerun()

    current = wizard.STEP_IDS[index]
    for pending in wizard.required_incomplete(status, upto=current):
        st.warning(
            t(
                "wizard.incomplete_warning",
                step=wizard.STEP_IDS.index(pending) + 1,
                name=wizard.step_name(pending),
                reason=t(f"wizard.step.{pending}.incomplete"),
            )
        )
    return current


def main() -> None:
    # set_page_config must be the first Streamlit call, so the tab title is
    # resolved from the stored preference before session state exists.
    boot_lang = load_prefs().get("lang")
    boot_lang = boot_lang if boot_lang in SUPPORTED_LANGS else DEFAULT_LANG
    st.set_page_config(page_title=t("app.title", lang=boot_lang), layout="wide")
    init_language()
    st.title(t("app.title"))

    if not ANNOTATIONS_DIR.is_dir():
        render_empty_state()

    quickstart_hidden = st.session_state.get("quickstart_dismissed", load_prefs().get("quickstart_dismissed", False))
    if not has_real_annotations() and not quickstart_hidden:
        render_quickstart()
        return

    lang = st.session_state["lang"]
    files = annotation_files()
    options = [str(p.relative_to(ROOT)) for p in files] + [NEW_DRAFT]
    # A stable key is required: autosave creates the draft file mid-session,
    # which changes `options`. Without a key Streamlit rebuilds the widget, the
    # selection snaps back to the first entry (the read-only example) and the
    # annotator is thrown out of the segment they were working on.
    selected = st.sidebar.selectbox(
        t("sidebar.song"), options, key="song_choice",
        format_func=lambda value, _lang=lang: t("sidebar.new_draft", lang=_lang) if value == NEW_DRAFT else value,
    )

    new_song_id = "new_song"
    if selected == NEW_DRAFT:
        new_song_id = st.sidebar.text_input(t("sidebar.song_id_input"), "new_song")
        ann_path = ANNOTATIONS_DIR / f"{new_song_id}.role_annotation.json"
    else:
        ann_path = ROOT / selected

    data = load_working_copy(selected, ann_path, new_song_id)
    data.setdefault("annotation", {})
    if selected == NEW_DRAFT:
        data["song_id"] = new_song_id
    read_only = ann_path == EXAMPLE

    render_sidebar(data, lang)
    st.caption(t("app.caption"))
    if read_only:
        st.info(t("quickstart.example_notice"))

    note_data = load_note_events_for_song(data.get("song_id", ""))
    if note_data is None and read_only:
        note_data = example_note_data()

    ctx = {
        "lang": lang,
        "note_data": note_data,
        "audio_available": bool(data.get("audio_path") and (ROOT / data["audio_path"]).is_file()),
        "report": check_annotation_consistency(data),
        "saved_once": st.session_state.get("saved_once", False),
        "read_only": read_only,
        "ann_path": ann_path,
    }

    maybe_autosave(data, ann_path, read_only)
    current = render_stepper(data, ctx)
    st.divider()
    STEP_RENDERERS[current](data, ctx)


if __name__ == "__main__":
    main()
