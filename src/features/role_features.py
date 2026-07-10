from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path
from statistics import mean, pstdev
from typing import Any


def _notes_for_voice(notes: list[dict[str, Any]], voice_id: str | None = None) -> list[dict[str, Any]]:
    selected = [n for n in notes if voice_id is None or n.get("voice_id") == voice_id]
    return sorted(selected, key=lambda n: (float(n.get("onset", 0.0)), float(n.get("pitch", 0.0))))


def _duration_bounds(notes: list[dict[str, Any]]) -> tuple[float, float]:
    if not notes:
        return 0.0, 0.0
    start = min(float(n.get("onset", 0.0)) for n in notes)
    end = max(float(n.get("onset", 0.0)) + float(n.get("duration", 0.0)) for n in notes)
    return start, end


def _intervals(notes: list[dict[str, Any]]) -> list[float]:
    return [float(b.get("pitch", 0.0)) - float(a.get("pitch", 0.0)) for a, b in zip(notes, notes[1:])]


def _onset_intervals(notes: list[dict[str, Any]]) -> list[float]:
    return [float(b.get("onset", 0.0)) - float(a.get("onset", 0.0)) for a, b in zip(notes, notes[1:]) if float(b.get("onset", 0.0)) >= float(a.get("onset", 0.0))]


def _max_monotonic_run(intervals: list[float]) -> int:
    best = 1
    current = 1
    prev_sign = 0
    for interval in intervals:
        sign = 1 if interval > 0 else -1 if interval < 0 else 0
        if sign != 0 and sign == prev_sign:
            current += 1
        elif sign != 0:
            current = 2
        else:
            current = 1
        prev_sign = sign
        best = max(best, current)
    return best


def _polyphony(notes: list[dict[str, Any]]) -> float:
    if len(notes) < 2:
        return 0.0
    overlap_pairs = 0
    total_pairs = 0
    for i, a in enumerate(notes):
        a0 = float(a.get("onset", 0.0))
        a1 = a0 + float(a.get("duration", 0.0))
        for b in notes[i + 1 :]:
            b0 = float(b.get("onset", 0.0))
            b1 = b0 + float(b.get("duration", 0.0))
            total_pairs += 1
            if max(a0, b0) < min(a1, b1):
                overlap_pairs += 1
    return overlap_pairs / total_pairs if total_pairs else 0.0


def _strong_beat_ratio(notes: list[dict[str, Any]], beats_per_bar: float = 4.0, beat_seconds: float = 0.5) -> float:
    if not notes:
        return 0.0
    strong = 0
    for note in notes:
        beat_pos = (float(note.get("onset", 0.0)) / beat_seconds) % beats_per_bar
        if abs(beat_pos - round(beat_pos)) < 0.08 and int(round(beat_pos)) in {0, 2}:
            strong += 1
    return strong / len(notes)


def _chord_tone_ratio(notes: list[dict[str, Any]]) -> float:
    # Placeholder until chord extraction is connected. C major/A minor tones give a stable smoke-test proxy.
    chord_classes = {0, 4, 7, 9}
    if not notes:
        return 0.0
    return sum(int(round(float(n.get("pitch", 0.0)))) % 12 in chord_classes for n in notes) / len(notes)


def _arpeggio_likelihood(notes: list[dict[str, Any]]) -> float:
    intervals = [abs(x) for x in _intervals(notes)]
    if not intervals:
        return 0.0
    chordish = sum(i in {3, 4, 5, 7, 8, 9, 12} for i in intervals) / len(intervals)
    return min(1.0, chordish * (1.0 + _max_monotonic_run(_intervals(notes)) / 12.0))


def _scale_run_likelihood(notes: list[dict[str, Any]]) -> float:
    intervals = [abs(x) for x in _intervals(notes)]
    if not intervals:
        return 0.0
    stepwise = sum(i in {1, 2} for i in intervals) / len(intervals)
    return min(1.0, stepwise * (_max_monotonic_run(_intervals(notes)) / max(2, len(notes))))


def _phrase_continuity(notes: list[dict[str, Any]]) -> float:
    gaps = []
    for a, b in zip(notes, notes[1:]):
        a_end = float(a.get("onset", 0.0)) + float(a.get("duration", 0.0))
        gaps.append(max(0.0, float(b.get("onset", 0.0)) - a_end))
    if not gaps:
        return 1.0 if notes else 0.0
    return 1.0 / (1.0 + mean(gaps))


def extract_voice_features(notes: list[dict[str, Any]], voice_id: str | None = None, duration: float | None = None) -> dict[str, Any]:
    voice_notes = _notes_for_voice(notes, voice_id)
    start, end = _duration_bounds(voice_notes)
    span = max(duration or (end - start), 1e-9)
    if not voice_notes:
        return {
            "voice_id": voice_id,
            "note_count": 0,
            "pitch_mean": None,
            "pitch_min": None,
            "pitch_max": None,
            "pitch_range": 0,
            "register_position": None,
            "note_density": 0.0,
            "onset_regularitiy": 0.0,
            "onset_regularity": 0.0,
            "duration_mean": 0.0,
            "polyphony": 0.0,
            "velocity_mean": 0.0,
            "strong_beat_ratio": 0.0,
            "chord_tone_ratio": 0.0,
            "stepwise_motion_ratio": 0.0,
            "leap_ratio": 0.0,
            "monotonic_run_length": 0,
            "arpeggio_likelihood": 0.0,
            "scale_run_likelihood": 0.0,
            "repetition_ratio": 0.0,
            "phrase_continuity": 0.0,
            "silence_ratio": 1.0,
            "temporary_register_crossing": False,
            "theme_contour_similarity": None,
        }
    pitches = [float(n["pitch"]) for n in voice_notes]
    durations = [float(n.get("duration", 0.0)) for n in voice_notes]
    velocities = [float(n.get("velocity", 64.0) if n.get("velocity") is not None else 64.0) for n in voice_notes]
    intervals = _intervals(voice_notes)
    abs_intervals = [abs(i) for i in intervals]
    onset_intervals = _onset_intervals(voice_notes)
    pitch_mean = mean(pitches)
    active_time = sum(durations)
    high_excursions = sum(1 for p in pitches if p > pitch_mean + 9)
    feature = {
        "voice_id": voice_id,
        "note_count": len(voice_notes),
        "pitch_mean": pitch_mean,
        "pitch_min": min(pitches),
        "pitch_max": max(pitches),
        "pitch_range": max(pitches) - min(pitches),
        "register_position": (pitch_mean - 21.0) / (108.0 - 21.0),
        "note_density": len(voice_notes) / span,
        "onset_regularity": 1.0 / (1.0 + (pstdev(onset_intervals) if len(onset_intervals) > 1 else 0.0)),
        "duration_mean": mean(durations),
        "polyphony": _polyphony(voice_notes),
        "velocity_mean": mean(velocities),
        "strong_beat_ratio": _strong_beat_ratio(voice_notes),
        "chord_tone_ratio": _chord_tone_ratio(voice_notes),
        "stepwise_motion_ratio": sum(i in {1, 2} for i in abs_intervals) / len(abs_intervals) if abs_intervals else 0.0,
        "leap_ratio": sum(i >= 5 for i in abs_intervals) / len(abs_intervals) if abs_intervals else 0.0,
        "monotonic_run_length": _max_monotonic_run(intervals),
        "arpeggio_likelihood": _arpeggio_likelihood(voice_notes),
        "scale_run_likelihood": _scale_run_likelihood(voice_notes),
        "repetition_ratio": sum(i == 0 for i in abs_intervals) / len(abs_intervals) if abs_intervals else 0.0,
        "phrase_continuity": _phrase_continuity(voice_notes),
        "silence_ratio": max(0.0, 1.0 - min(active_time, span) / span),
        "temporary_register_crossing": high_excursions > 0 and high_excursions <= max(1, math.ceil(0.2 * len(voice_notes))),
        "theme_contour_similarity": None,
    }
    feature["onset_regularitiy"] = feature["onset_regularity"]
    return feature


def extract_features_from_analysis(data: dict[str, Any]) -> dict[str, Any]:
    duration = float(data.get("duration") or 0.0)
    voices: dict[str, list[dict[str, Any]]] = {}
    for track in data.get("tracks", []):
        for note in track.get("notes", []):
            voice_id = note.get("voice_id") or track.get("track_id")
            note_copy = dict(note)
            note_copy["voice_id"] = voice_id
            voices.setdefault(voice_id, []).append(note_copy)
    return {
        "schema_version": "1.0.0",
        "song_id": data.get("song_id"),
        "duration": duration,
        "voice_features": [extract_voice_features(notes, voice_id=vid, duration=duration) for vid, notes in sorted(voices.items())],
    }


def load_note_json(path: str | Path) -> dict[str, Any]:
    with Path(path).open("r", encoding="utf-8") as f:
        return json.load(f)

