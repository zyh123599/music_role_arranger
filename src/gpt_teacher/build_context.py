from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.schemas.constants import ROLES, TECHNIQUES


def build_context(
    analysis: dict[str, Any],
    features: dict[str, Any],
    segment_id: str | None = None,
    previous_roles: list[dict[str, Any]] | None = None,
    next_roles: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    segments = analysis.get("segments", [])
    segment = next((s for s in segments if s.get("segment_id") == segment_id), segments[0] if segments else {})
    feature_by_voice = {f.get("voice_id"): f for f in features.get("voice_features", [])}
    candidates = []
    for voice_id, feat in sorted(feature_by_voice.items()):
        candidates.append({
            "voice_id": voice_id,
            "track_id": feat.get("track_id"),
            "features": feat,
            "technique_candidates": infer_technique_candidates(feat),
            "theme_similarity": feat.get("theme_contour_similarity"),
            "temporary_register_crossing": bool(feat.get("temporary_register_crossing")),
        })
    return {
        "schema_version": "1.0.0",
        "prompt_version": "phase1_role_teacher_v0.1",
        "song_id": analysis.get("song_id"),
        "segment": {
            "segment_id": segment.get("segment_id", segment_id),
            "start": segment.get("start"),
            "end": segment.get("end"),
            "section": segment.get("section"),
            "bar_start": segment.get("bar_start"),
            "bar_end": segment.get("bar_end"),
            "phrase_boundary": segment.get("phrase_boundary"),
        },
        "beats": analysis.get("beats", []),
        "bars": analysis.get("bars", []),
        "chords": analysis.get("chords", []),
        "candidate_voices": candidates,
        "previous_roles": previous_roles or [],
        "next_roles": next_roles or [],
        "allowed_roles": ROLES,
        "allowed_techniques": TECHNIQUES,
        "instructions": {
            "allow_multiple_primary": True,
            "allow_no_unique_primary": True,
            "do_not_overwrite_human_labels": True,
            "json_only": True
        }
    }


def infer_technique_candidates(feature: dict[str, Any]) -> list[str]:
    out: list[str] = []
    if feature.get("scale_run_likelihood", 0) >= 0.55:
        out.append("SCALE_RUN")
    if feature.get("arpeggio_likelihood", 0) >= 0.55:
        out.append("ARPEGGIO")
    if feature.get("repetition_ratio", 0) >= 0.5:
        out.append("REPEATED_NOTE")
    if feature.get("pitch_mean") is not None and feature.get("pitch_mean", 0) < 48:
        out.append("BASS_LINE")
    if not out:
        out.append("UNKNOWN")
    return out


def load_json(path: str | Path) -> dict[str, Any]:
    with Path(path).open("r", encoding="utf-8") as f:
        return json.load(f)

