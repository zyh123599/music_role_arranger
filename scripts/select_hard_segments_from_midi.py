#!/usr/bin/env python
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
from pathlib import Path
from statistics import mean, median
from typing import Any

import mido

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.inventory_animenz_midi import active_note_stats, midi_files
from src.media.midi_parser import MidiIngestError, parse_midi, render_midi_if_possible


def safe_id(text: str, max_len: int = 80) -> str:
    cleaned = re.sub(r"[^0-9A-Za-z_\-\u4e00-\u9fff]+", "_", text).strip("_")
    return cleaned[:max_len] or "segment"


def notes_in_window(notes: list[dict[str, Any]], start: float, end: float) -> list[dict[str, Any]]:
    out = []
    for note in notes:
        n0 = float(note["onset"])
        n1 = n0 + float(note["duration"])
        if max(start, n0) < min(end, n1):
            out.append(note)
    return sorted(out, key=lambda n: (float(n["onset"]), int(n["pitch"])))


def interval_stats(notes: list[dict[str, Any]]) -> dict[str, float]:
    if len(notes) < 2:
        return {"arpeggio_likelihood": 0.0, "scale_run_likelihood": 0.0, "monotonic_run_length": 0.0}
    intervals = [int(b["pitch"]) - int(a["pitch"]) for a, b in zip(notes, notes[1:]) if abs(float(b["onset"]) - float(a["onset"])) <= 1.5]
    if not intervals:
        return {"arpeggio_likelihood": 0.0, "scale_run_likelihood": 0.0, "monotonic_run_length": 0.0}
    abs_intervals = [abs(i) for i in intervals]
    chordish = sum(i in {3, 4, 5, 7, 8, 9, 12} for i in abs_intervals) / len(abs_intervals)
    stepwise = sum(i in {1, 2} for i in abs_intervals) / len(abs_intervals)
    best = 1
    cur = 1
    prev = 0
    for interval in intervals:
        sign = 1 if interval > 0 else -1 if interval < 0 else 0
        if sign and sign == prev:
            cur += 1
        elif sign:
            cur = 2
        else:
            cur = 1
        prev = sign
        best = max(best, cur)
    return {
        "arpeggio_likelihood": min(1.0, chordish * (1.0 + best / 12.0)),
        "scale_run_likelihood": min(1.0, stepwise * (best / max(2, len(notes)))),
        "monotonic_run_length": float(best),
    }


def octave_doubling_likelihood(notes: list[dict[str, Any]]) -> float:
    if not notes:
        return 0.0
    by_onset: dict[float, list[int]] = {}
    for note in notes:
        key = round(float(note["onset"]) / 0.05) * 0.05
        by_onset.setdefault(key, []).append(int(note["pitch"]))
    doubled = 0
    total = 0
    for pitches in by_onset.values():
        pitch_set = set(pitches)
        total += len(pitches)
        doubled += sum(1 for p in pitch_set if p + 12 in pitch_set or p - 12 in pitch_set)
    return doubled / total if total else 0.0


def pitch_overlap(low_notes: list[dict[str, Any]], high_notes: list[dict[str, Any]]) -> float:
    if not low_notes or not high_notes:
        return 0.0
    low_min = min(int(n["pitch"]) for n in low_notes)
    low_max = max(int(n["pitch"]) for n in low_notes)
    high_min = min(int(n["pitch"]) for n in high_notes)
    high_max = max(int(n["pitch"]) for n in high_notes)
    overlap = max(0, min(low_max, high_max) - max(low_min, high_min))
    union = max(low_max, high_max) - min(low_min, high_min)
    return overlap / union if union else 0.0


def segment_features(path: Path, parsed: dict[str, Any], start: float, end: float) -> dict[str, Any] | None:
    notes = notes_in_window(parsed["note_events"], start, end)
    if len(notes) < 8:
        return None
    duration = end - start
    pitches = [int(n["pitch"]) for n in notes]
    low_notes = [n for n in notes if int(n["pitch"]) < 60]
    high_notes = [n for n in notes if int(n["pitch"]) >= 60]
    stats = active_note_stats(notes, duration)
    interval = interval_stats(notes)
    low_max = max((int(n["pitch"]) for n in low_notes), default=None)
    low_median = median([int(n["pitch"]) for n in low_notes]) if low_notes else None
    pitch_med = median(pitches)
    temporary_crossing = bool(low_notes and low_max is not None and low_median is not None and low_median < 55 and low_max >= 64)
    high_register_accomp = 0.0
    is_accomp = path.stem.endswith("_accomp")
    if is_accomp:
        high_register_accomp = min(1.0, (max(pitches) - 64) / 24.0) * min(1.0, stats["note_density"] / 10.0)
        high_register_accomp = max(high_register_accomp, 0.5 * max(interval["arpeggio_likelihood"], interval["scale_run_likelihood"]))
    melody_middle = 1.0 if 55 <= pitch_med <= 72 and stats["polyphony_avg"] >= 2.0 and max(pitches) >= 76 else 0.0
    inner_complexity = min(1.0, stats["polyphony_avg"] / 5.0) * min(1.0, (max(pitches) - min(pitches)) / 48.0)
    density_style = min(1.0, stats["note_density"] / 18.0) * min(1.0, stats["polyphony_avg"] / 4.0)
    ambiguity = min(1.0, 0.25 * pitch_overlap(low_notes, high_notes) + 0.25 * inner_complexity + 0.25 * density_style + 0.25 * octave_doubling_likelihood(notes))
    score = (
        2.0 * float(temporary_crossing)
        + 1.6 * max(interval["arpeggio_likelihood"], interval["scale_run_likelihood"])
        + 1.4 * high_register_accomp
        + 1.2 * melody_middle
        + 1.0 * octave_doubling_likelihood(notes)
        + 1.0 * inner_complexity
        + 1.0 * density_style
        + 1.2 * ambiguity
    )
    reasons = []
    if temporary_crossing:
        reasons.append("LOW_VOICE_REGISTER_CROSSING")
    if high_register_accomp >= 0.35:
        reasons.append("HIGH_REGISTER_ACCOMPANIMENT")
    if interval["arpeggio_likelihood"] >= 0.45:
        reasons.append("ARPEGGIO_OR_BROKEN_CHORD")
    if interval["scale_run_likelihood"] >= 0.25:
        reasons.append("SCALE_RUN")
    if octave_doubling_likelihood(notes) >= 0.2:
        reasons.append("OCTAVE_DOUBLING")
    if melody_middle:
        reasons.append("POSSIBLE_MELODY_IN_MIDDLE")
    if inner_complexity >= 0.35:
        reasons.append("INNER_VOICE_COMPLEXITY")
    if density_style >= 0.35:
        reasons.append("HIGH_DENSITY_ANIMENZ_TEXTURE")
    if ambiguity >= 0.35:
        reasons.append("MULTIPLE_REASONABLE_INTERPRETATIONS")
    return {
        "midi_path": str(path),
        "file_name": path.name,
        "stem": path.stem,
        "segment_id": f"{safe_id(path.stem)}_{start:.1f}_{end:.1f}",
        "start": round(start, 3),
        "end": round(end, 3),
        "duration": round(duration, 3),
        "note_count": len(notes),
        "note_density": stats["note_density"],
        "pitch_min": min(pitches),
        "pitch_max": max(pitches),
        "pitch_range": max(pitches) - min(pitches),
        "left_right_hand_pitch_overlap": pitch_overlap(low_notes, high_notes),
        "temporary_register_crossing": temporary_crossing,
        "arpeggio_likelihood": interval["arpeggio_likelihood"],
        "scale_run_likelihood": interval["scale_run_likelihood"],
        "octave_doubling_likelihood": octave_doubling_likelihood(notes),
        "polyphony": stats["polyphony_avg"],
        "polyphony_max": stats["polyphony_max"],
        "high_register_accompaniment_likelihood": high_register_accomp,
        "possible_melody_in_middle_indicator": melody_middle,
        "inner_voice_complexity": inner_complexity,
        "animenz_density_texture": density_style,
        "ambiguity_likelihood": ambiguity,
        "score": score,
        "reasons": reasons,
    }


def choose_window(duration: float, requested: float | None) -> float:
    if requested:
        return requested
    if duration < 40:
        return 10.0
    if duration < 120:
        return 15.0
    return 20.0


def collect_segments(input_root: Path, window_seconds: float | None, hop_ratio: float) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for path in midi_files(input_root):
        try:
            parsed = parse_midi(path, song_id=path.stem)
        except (MidiIngestError, OSError, ValueError):
            continue
        duration = float(parsed.get("duration") or 0.0)
        if duration <= 0:
            continue
        window = choose_window(duration, window_seconds)
        hop = max(5.0, window * hop_ratio)
        start = 0.0
        while start < duration:
            end = min(duration, start + window)
            if end - start >= min(10.0, window):
                features = segment_features(path, parsed, start, end)
                if features:
                    rows.append(features)
            start += hop
    rows.sort(key=lambda r: r["score"], reverse=True)
    for rank, row in enumerate(rows, 1):
        row["rank"] = rank
    return rows


def write_csv(rows: list[dict[str, Any]], out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "rank", "score", "file_name", "midi_path", "segment_id", "start", "end", "duration",
        "note_count", "note_density", "pitch_min", "pitch_max", "pitch_range",
        "left_right_hand_pitch_overlap", "temporary_register_crossing", "arpeggio_likelihood",
        "scale_run_likelihood", "octave_doubling_likelihood", "polyphony", "polyphony_max",
        "high_register_accompaniment_likelihood", "possible_melody_in_middle_indicator",
        "inner_voice_complexity", "animenz_density_texture", "ambiguity_likelihood", "reasons",
    ]
    with out.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            out_row = dict(row)
            out_row["reasons"] = "|".join(row.get("reasons", []))
            writer.writerow({k: out_row.get(k) for k in fields})


def write_segment_midi(row: dict[str, Any], out_path: Path) -> None:
    parsed = parse_midi(row["midi_path"], song_id=row["segment_id"])
    notes = notes_in_window(parsed["note_events"], float(row["start"]), float(row["end"]))
    tempo = int(60000000 / float(parsed.get("tempo") or 120.0))
    ticks_per_beat = 480
    mid = mido.MidiFile(ticks_per_beat=ticks_per_beat)
    track = mido.MidiTrack()
    track.append(mido.MetaMessage("set_tempo", tempo=tempo, time=0))
    last_tick = 0
    events: list[tuple[int, mido.Message]] = []
    for note in notes:
        start_tick = int(round((float(note["onset"]) - float(row["start"])) * ticks_per_beat * float(parsed.get("tempo") or 120.0) / 60.0))
        end_tick = int(round((float(note["onset"]) + float(note["duration"]) - float(row["start"])) * ticks_per_beat * float(parsed.get("tempo") or 120.0) / 60.0))
        channel = int(note.get("channel") or 0)
        pitch = int(note["pitch"])
        velocity = int(note.get("velocity") or 64)
        events.append((max(0, start_tick), mido.Message("note_on", note=pitch, velocity=velocity, channel=channel, time=0)))
        events.append((max(0, end_tick), mido.Message("note_off", note=pitch, velocity=0, channel=channel, time=0)))
    events.sort(key=lambda x: (x[0], 0 if x[1].type == "note_off" else 1))
    for tick, msg in events:
        msg.time = max(0, tick - last_tick)
        track.append(msg)
        last_tick = tick
    mid.tracks.append(track)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    mid.save(out_path)


def render_top_segments(rows: list[dict[str, Any]], out_dir: Path, limit: int) -> list[dict[str, Any]]:
    reports: list[dict[str, Any]] = []
    for row in rows[:limit]:
        clip_id = safe_id(row["segment_id"])
        midi_clip = out_dir / f"{clip_id}.mid"
        wav_clip = out_dir / f"{clip_id}.wav"
        try:
            write_segment_midi(row, midi_clip)
            render = render_midi_if_possible(midi_clip, wav_clip)
        except Exception as exc:
            render = {"rendered": False, "reason": str(exc), "wav_path": None}
        reports.append({"segment_id": row["segment_id"], "midi_clip": str(midi_clip), "render": render})
    return reports


def manifest_from_top(rows: list[dict[str, Any]], render_reports: list[dict[str, Any]], out: Path, limit: int) -> None:
    render_by_segment = {r["segment_id"]: r for r in render_reports}
    samples = []
    for row in rows[:limit]:
        samples.append({
            "song_id": f"animenz_{row['rank']:02d}_{safe_id(row['stem'], 48)}",
            "source_midi": row["midi_path"],
            "segment_id": row["segment_id"],
            "start": row["start"],
            "end": row["end"],
            "source": "local Animenz processed MIDI directory",
            "license": "needs user confirmation before public use",
            "annotation_goal": "Manual review of dynamic piano voice roles in a hard Animenz-style texture.",
            "expected_difficulty": row["reasons"],
            "feature_summary": {
                "score": row["score"],
                "note_density": row["note_density"],
                "pitch_range": row["pitch_range"],
                "polyphony": row["polyphony"],
                "temporary_register_crossing": row["temporary_register_crossing"],
                "arpeggio_likelihood": row["arpeggio_likelihood"],
                "scale_run_likelihood": row["scale_run_likelihood"],
                "octave_doubling_likelihood": row["octave_doubling_likelihood"],
                "high_register_accompaniment_likelihood": row["high_register_accompaniment_likelihood"],
                "possible_melody_in_middle_indicator": row["possible_melody_in_middle_indicator"],
            },
            "preview": render_by_segment.get(row["segment_id"], {}),
            "completion_status": "candidate_needs_human_annotation",
        })
    manifest = {
        "schema_version": "1.0.0",
        "batch_id": "animenz_first_batch_candidates",
        "status": "candidate_segments_not_gold",
        "policy": "Do not treat these as Gold labels. These are ranked candidates for human annotation.",
        "samples": samples,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Select hard annotation segments from Animenz MIDI files.")
    parser.add_argument("--input-root", default="/mnt/sdb/gm/zyh/music/data/animenz_processed")
    parser.add_argument("--window-seconds", type=float, default=None)
    parser.add_argument("--hop-ratio", type=float, default=0.5)
    parser.add_argument("--out-csv", default="outputs/phase1_annotation/animenz_hard_segment_candidates.csv")
    parser.add_argument("--out-json", default="outputs/phase1_annotation/animenz_hard_segment_candidates.json")
    parser.add_argument("--manifest-out", default="data/hard_set/manifests/animenz_first_batch_candidates.json")
    parser.add_argument("--audio-dir", default="outputs/phase1_annotation/animenz_candidate_audio")
    parser.add_argument("--top-k", type=int, default=10)
    args = parser.parse_args()
    rows = collect_segments(Path(args.input_root), args.window_seconds, args.hop_ratio)
    write_csv(rows, Path(args.out_csv))
    render_reports = render_top_segments(rows, Path(args.audio_dir), args.top_k)
    summary = {
        "input_root": args.input_root,
        "segment_count": len(rows),
        "top_k": args.top_k,
        "render_reports": render_reports,
        "rows": rows,
    }
    out_json = Path(args.out_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    manifest_from_top(rows, render_reports, Path(args.manifest_out), args.top_k)
    print(json.dumps({k: v for k, v in summary.items() if k != "rows"}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

