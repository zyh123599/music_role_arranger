from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.annotation.storage import empty_annotation, load_annotation, save_annotation_versioned
from src.schemas.constants import HANDOFF_TYPES, ROLES, TECHNIQUES
from src.schemas.validation import ValidationError, validate_role_annotation

try:
    import streamlit as st
except ModuleNotFoundError as exc:  # pragma: no cover - exercised by direct app launch
    raise SystemExit("Streamlit is not installed. Install it in an isolated env, then run: streamlit run apps/annotation_app.py") from exc


DATA_ROOT = ROOT / "data/hard_set"
EXAMPLE = ROOT / "data/examples/synthetic_role_annotation.json"


def annotation_files() -> list[Path]:
    files = sorted((DATA_ROOT / "annotations").glob("*.json"))
    if EXAMPLE.exists():
        files.insert(0, EXAMPLE)
    return files


def manifest_files() -> list[Path]:
    return sorted((DATA_ROOT / "manifests").glob("*.json"))


def load_note_events_for_song(song_id: str) -> dict | None:
    candidates = sorted((DATA_ROOT / "note_events" / song_id).glob("*.note_events.json"))
    if not candidates:
        return None
    with candidates[0].open("r", encoding="utf-8") as f:
        return json.load(f)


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


def pitch_range_text(notes: list[dict]) -> str:
    if not notes:
        return "No notes in current segment."
    pitches = [int(n["pitch"]) for n in notes]
    return f"Pitch range: {min(pitches)}-{max(pitches)} ({len(notes)} notes shown)"


def piano_roll(notes: list[dict]) -> None:
    if not notes:
        return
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


def load_working_copy(selected: str, ann_path: Path, new_song_id: str) -> dict:
    """Keep the in-progress annotation in session_state so edits survive reruns.

    The disk copy is read only when the selected song changes; every mutation
    (tracks, voices, segments, handoffs) then accumulates in memory until the
    user saves. Without this, Streamlit reloads from disk on every widget
    interaction and silently drops uncommitted segments.
    """
    if st.session_state.get("loaded_key") != selected:
        if selected == "<new draft>":
            st.session_state["work"] = empty_annotation(new_song_id)
        else:
            st.session_state["work"] = load_annotation(ann_path)
        st.session_state["loaded_key"] = selected
        st.session_state["pending_voices"] = []
    return st.session_state["work"]


def main() -> None:
    st.set_page_config(page_title="Role Annotation", layout="wide")
    st.title("Dynamic Role Annotation")

    files = annotation_files()
    selected = st.sidebar.selectbox("Song", [str(p.relative_to(ROOT)) for p in files] + ["<new draft>"])
    new_song_id = "new_song"
    if selected == "<new draft>":
        new_song_id = st.sidebar.text_input("Song ID", "new_song")
        ann_path = DATA_ROOT / "annotations" / f"{new_song_id}.role_annotation.json"
    else:
        ann_path = ROOT / selected

    data = load_working_copy(selected, ann_path, new_song_id)

    with st.sidebar.expander("Imported sample manifests"):
        manifests = manifest_files()
        if manifests:
            manifest_choice = st.selectbox("Manifest", [""] + [str(p.relative_to(ROOT)) for p in manifests])
            if manifest_choice:
                manifest = json.loads((ROOT / manifest_choice).read_text(encoding="utf-8"))
                st.json({
                    "song_id": manifest.get("song_id"),
                    "media_type": manifest.get("media_type"),
                    "duration": manifest.get("duration"),
                    "note_events_path": manifest.get("note_events_path"),
                    "music_analysis_path": manifest.get("music_analysis_path"),
                    "preview_audio": manifest.get("preview_audio"),
                })
        else:
            st.write("No imported sample manifests yet.")

    st.caption("Synthetic examples are for UI smoke tests only and are not model evidence.")
    if data.get("audio_path") and (ROOT / data["audio_path"]).exists():
        st.audio(str(ROOT / data["audio_path"]))
    else:
        st.info("No playable audio file is attached yet.")

    with st.sidebar:
        data["song_id"] = st.text_input("song_id", data.get("song_id", ""))
        data["title"] = st.text_input("title", data.get("title") or "")
        data["audio_path"] = st.text_input("audio_path", data.get("audio_path", ""))
        data["duration"] = st.number_input("duration", value=float(data.get("duration") or 0.0), min_value=0.0)
        data["tempo"] = st.number_input("tempo", value=float(data.get("tempo") or 0.0), min_value=0.0)
        data["time_signature"] = st.text_input("time_signature", data.get("time_signature") or "4/4")
        data.setdefault("annotation", {})
        current_status = data["annotation"].get("status", "draft")
        data["annotation"]["status"] = st.selectbox("annotation status", ["draft", "review", "final"], index=["draft", "review", "final"].index(current_status) if current_status in ["draft", "review", "final"] else 0)
        data["annotation"]["annotator"] = st.text_input("annotator", data["annotation"].get("annotator") or "")

    note_data = load_note_events_for_song(data.get("song_id", ""))

    tab_segments, tab_tracks, tab_handoffs, tab_notes, tab_export = st.tabs(["Segments", "Tracks/Voices", "Handoffs", "Notes", "Export"])

    with tab_tracks:
        st.subheader("Tracks")
        new_track = st.text_input("New track_id", "piano")
        new_inst = st.text_input("Instrument", "piano")
        if st.button("Add Track"):
            if not any(t["track_id"] == new_track for t in data.setdefault("tracks", [])):
                data["tracks"].append({"track_id": new_track, "name": new_track, "instrument": new_inst, "source_type": "manual"})
        st.dataframe(data.get("tracks", []), use_container_width=True)

        st.subheader("Voice Streams")
        track_ids = [t["track_id"] for t in data.get("tracks", [])] or [""]
        new_voice = st.text_input("New voice_id", "piano_upper_1")
        voice_track = st.selectbox("Voice track", track_ids)
        if st.button("Add Voice Stream"):
            if not any(v["voice_id"] == new_voice for v in data.setdefault("voice_streams", [])):
                data["voice_streams"].append({"voice_id": new_voice, "track_id": voice_track, "start": None, "end": None, "description": ""})
        st.dataframe(data.get("voice_streams", []), use_container_width=True)

    with tab_segments:
        st.subheader("① 定义时间窗（一个 segment 一个窗口）")
        cols = st.columns(4)
        start = cols[0].number_input("start", min_value=0.0, value=0.0, step=0.5, key="win_start")
        unit = cols[1].selectbox("unit", ["half_bar", "one_bar", "two_bars", "free"], key="win_unit")
        default_len = {"half_bar": 1.0, "one_bar": 2.0, "two_bars": 4.0, "free": 5.0}[unit]
        end = cols[2].number_input("end", min_value=start + 0.1, value=start + default_len, step=0.5, key="win_end")
        section = cols[3].text_input("section", "unknown", key="win_section")
        no_unique = st.checkbox("No unique primary melody（本窗口没有唯一主旋律）", key="win_no_unique")

        window_notes = notes_in_range(
            note_data, start, end,
            [t["track_id"] for t in note_data.get("tracks", [])] if note_data else [],
        )
        st.caption("本窗口音符：" + pitch_range_text(window_notes))
        piano_roll(window_notes)

        st.subheader("② 逐个添加声部角色到暂存")
        voice_ids = [v["voice_id"] for v in data.get("voice_streams", [])]
        vcols = st.columns(3)
        chosen_voice = vcols[0].selectbox("Voice Stream", voice_ids or [""])
        role = vcols[1].selectbox("Role", ROLES)
        theme_id = vcols[2].text_input("Theme ID", "")
        techniques = st.multiselect("Techniques", TECHNIQUES, default=["UNKNOWN"])
        ccols = st.columns(4)
        confidence = ccols[0].slider("Confidence", 0.0, 1.0, 0.75, 0.01)
        shared_primary = ccols[1].checkbox("Shared primary")
        temp_crossing = ccols[2].checkbox("Temp register crossing")
        ambiguous = ccols[3].checkbox("Ambiguous")
        seg_notes = st.text_area("Notes（记录困惑/难点/理由）", "")
        if st.button("➕ 添加此声部到暂存"):
            if chosen_voice:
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

        pending = st.session_state.setdefault("pending_voices", [])
        st.caption(f"暂存声部（将合并为同一个 segment）：{len(pending)} 条")
        if pending:
            st.dataframe(
                [{"voice": p["voice_id"], "role": p["role"], "techniques": ", ".join(p["techniques"]), "theme": p["theme_id"], "conf": p["role_confidence"]} for p in pending],
                use_container_width=True,
            )
        bcols = st.columns(2)
        if bcols[0].button("✅ 提交为一个 segment", disabled=not pending):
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
        if bcols[1].button("🗑 清空暂存", disabled=not pending):
            st.session_state["pending_voices"] = []
            st.rerun()

        st.subheader("③ 已提交的 segments")
        segs = data.get("segments", [])
        del_idx = None
        for i, seg in enumerate(segs):
            rcols = st.columns([6, 1])
            summary = ", ".join(f"{v['voice_id']}:{v['role']}" for v in seg.get("voices", []))
            rcols[0].write(f"**{seg['segment_id']}**  {seg['start']}–{seg['end']}s  ({len(seg.get('voices', []))} 声部)  {summary}")
            if rcols[1].button("删除", key=f"del_seg_{i}"):
                del_idx = i
        if del_idx is not None:
            segs.pop(del_idx)
            st.rerun()
        st.dataframe(timeline_rows(data), use_container_width=True)

    with tab_handoffs:
        voice_ids = [v["voice_id"] for v in data.get("voice_streams", [])] or [""]
        source = st.selectbox("source_voice", voice_ids, key="handoff_source")
        target = st.selectbox("target_voice", voice_ids, key="handoff_target")
        handoff_start = st.number_input("handoff start", min_value=0.0, value=0.0, step=0.5)
        handoff_type = st.selectbox("handoff_type", HANDOFF_TYPES)
        handoff_theme = st.text_input("theme_id (同一主题换声部时保持一致)", "")
        handoff_conf = st.slider("handoff confidence", 0.0, 1.0, 0.7, 0.01)
        if st.button("Add Handoff"):
            data.setdefault("handoffs", []).append({
                "source_voice": source,
                "target_voice": target,
                "start_time": handoff_start,
                "handoff_type": handoff_type,
                "theme_id": handoff_theme or None,
                "confidence": handoff_conf,
                "notes": None,
            })
        st.dataframe(data.get("handoffs", []), use_container_width=True)

    with tab_notes:
        if not note_data:
            st.info("No MIDI/note-events JSON is attached for this song yet.")
        else:
            st.subheader("MIDI / Note Events")
            st.write({
                "duration": note_data.get("duration"),
                "tempo": note_data.get("tempo"),
                "time_signature": note_data.get("time_signature"),
                "note_count": len(note_data.get("note_events", [])),
            })
            track_rows = note_data.get("tracks", [])
            st.dataframe(track_rows, use_container_width=True)
            track_ids = [t["track_id"] for t in track_rows]
            enabled_tracks = st.multiselect("Track filter", track_ids, default=track_ids)
            note_start = st.number_input("Note view start", min_value=0.0, value=0.0, step=0.5)
            note_end = st.number_input("Note view end", min_value=note_start + 0.1, value=min(float(note_data.get("duration") or note_start + 4.0), note_start + 4.0), step=0.5)
            current = notes_in_range(note_data, note_start, note_end, enabled_tracks)
            st.caption(pitch_range_text(current))
            st.dataframe(current, use_container_width=True)
            piano_roll(current)

    with tab_export:
        try:
            validate_role_annotation(data)
            st.success("Schema validation passed.")
        except ValidationError as exc:
            st.error(f"Schema validation failed: {exc}")
        out_path = st.text_input("Save path", str(ann_path.relative_to(ROOT) if ann_path.is_relative_to(ROOT) else ann_path))
        if st.button("Save Draft / Export JSON"):
            saved = save_annotation_versioned(data, ROOT / out_path)
            st.success(f"Saved {saved}")
        st.download_button("Download JSON", json.dumps(data, indent=2, ensure_ascii=False), file_name=f"{data['song_id']}.role_annotation.json")


if __name__ == "__main__":
    main()
