"""Note loading and the note-relative quantities the baselines need.

``role_features.extract_voice_features`` takes a *group* of notes and returns
one feature vector, so every note inside one context window would score
identically. Telling notes apart needs quantities that compare a note to the
notes sounding beside it, which that module does not provide. They are
computed here rather than added there, so the feature layer keeps its single
responsibility.

Note identity is derived, never stored: ``track_id:onset:pitch`` is stable
across re-ingest of the same MIDI, and was verified collision-free across all
621 notes of the three ingested segments.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
NOTE_EVENTS_DIR = ROOT / "data/hard_set/note_events"

# Notes shorter than this are treated as instantaneous when computing the
# fraction of their life spent as the top voice, so a grace note does not
# divide by ~zero.
MIN_DURATION = 1e-6


def note_events_path(segment_id: str) -> Path:
    return NOTE_EVENTS_DIR / segment_id / f"{segment_id}.note_events.json"


def load_note_events(segment_id: str) -> dict[str, Any]:
    path = note_events_path(segment_id)
    if not path.is_file():
        raise FileNotFoundError(f"no note events for segment '{segment_id}': {path}")
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def note_id(note: dict[str, Any]) -> str:
    return f"{note['track_id']}:{float(note['onset']):.4f}:{int(note['pitch'])}"


def prepare_notes(note_data: dict[str, Any]) -> list[dict[str, Any]]:
    """Normalise note events and attach a derived id, onset and offset."""
    prepared = []
    for raw in note_data.get("note_events", []):
        onset = float(raw["onset"])
        duration = max(float(raw.get("duration", 0.0)), 0.0)
        note = dict(raw)
        note["onset"] = onset
        note["duration"] = duration
        note["offset"] = onset + duration
        note["pitch"] = int(raw["pitch"])
        note["note_id"] = note_id(raw)
        prepared.append(note)
    prepared.sort(key=lambda n: (n["onset"], n["track_id"], n["pitch"]))
    return prepared


def sounding_intervals(notes: list[dict[str, Any]]) -> list[tuple[float, float, list[dict[str, Any]]]]:
    """Split time at every onset and offset, listing what sounds in each slice.

    Roles are decided per moment, but written per note, so the baselines need
    both views: this is the per-moment one.
    """
    boundaries = sorted({n["onset"] for n in notes} | {n["offset"] for n in notes})
    slices = []
    for left, right in zip(boundaries, boundaries[1:]):
        if right - left <= 0:
            continue
        sounding = [n for n in notes if n["onset"] <= left and n["offset"] >= right]
        if sounding:
            slices.append((left, right, sounding))
    return slices


def relative_quantities(notes: list[dict[str, Any]]) -> dict[str, dict[str, float]]:
    """Per note: how high it sits, how long it leads, how crowded it is.

    - ``top_voice_fraction``  share of the note's life spent as the highest
      sounding pitch. B0 thresholds this at 0.5.
    - ``bottom_voice_fraction``  the same for the lowest pitch.
    - ``pitch_percentile``  duration-weighted rank among simultaneous notes,
      with ties counted as half. A note sounding alone reads 0.5, not 1.0:
      being unaccompanied says nothing about register.
    - ``concurrency``  duration-weighted count of notes sounding alongside it.
    """
    totals: dict[str, dict[str, float]] = {
        n["note_id"]: {"top": 0.0, "bottom": 0.0, "rank": 0.0, "crowd": 0.0, "covered": 0.0}
        for n in notes
    }
    for left, right, sounding in sounding_intervals(notes):
        span = right - left
        pitches = [n["pitch"] for n in sounding]
        highest, lowest = max(pitches), min(pitches)
        for note in sounding:
            bucket = totals[note["note_id"]]
            bucket["covered"] += span
            if note["pitch"] == highest:
                bucket["top"] += span
            if note["pitch"] == lowest:
                bucket["bottom"] += span
            below = sum(1 for p in pitches if p < note["pitch"])
            equal = sum(1 for p in pitches if p == note["pitch"])
            bucket["rank"] += span * (below + 0.5 * equal) / len(pitches)
            bucket["crowd"] += span * len(pitches)

    out: dict[str, dict[str, float]] = {}
    for note in notes:
        bucket = totals[note["note_id"]]
        covered = max(bucket["covered"], MIN_DURATION)
        out[note["note_id"]] = {
            "top_voice_fraction": bucket["top"] / covered,
            "bottom_voice_fraction": bucket["bottom"] / covered,
            "pitch_percentile": bucket["rank"] / covered,
            "concurrency": bucket["crowd"] / covered,
        }
    return out


def context_notes(notes: list[dict[str, Any]], note: dict[str, Any], window: float) -> list[dict[str, Any]]:
    """Notes of the same track surrounding ``note``, for feature extraction."""
    left = note["onset"] - window
    right = note["offset"] + window
    return [
        other for other in notes
        if other["track_id"] == note["track_id"] and other["offset"] > left and other["onset"] < right
    ]
