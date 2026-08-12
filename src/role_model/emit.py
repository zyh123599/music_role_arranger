"""Turn per-note predictions into a schema-valid role annotation.

The v1 schema is voice-centric: ``segment.voices[]`` requires a ``voice_id``.
Predictions are per note, so each note becomes one entry whose ``voice_id`` is
its derived note id, with the real handle repeated in ``note_ids``.

``voice_streams`` is emitted empty on purpose. That is both honest -- these
baselines do not model voices -- and load-bearing: the validator only checks
``voice_id`` against the declared streams when the list is non-empty, so an
empty list is what lets a note id stand in that field.

This shape is a compromise with the current schema, not a design. Under the
planned v0.2 the entry becomes a ``role_span`` carrying ``note_ids`` directly.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from src.schemas.validation import ValidationError, validate_role_annotation

SCHEMA_VERSION = "1.0.0"


def build_annotation(
    segment_id: str,
    note_data: dict[str, Any],
    notes: list[dict[str, Any]],
    predictions: dict[str, dict[str, Any]],
    baseline: str,
    params: dict[str, Any] | None = None,
    audio_path: str = "",
) -> dict[str, Any]:
    duration = float(note_data.get("duration") or 0.0)
    if duration <= 0.0:
        duration = max((n["offset"] for n in notes), default=1.0)

    voices = []
    for note in notes:
        prediction = predictions[note["note_id"]]
        voices.append({
            "voice_id": note["note_id"],
            "track_id": note["track_id"],
            "role": prediction["role"],
            "role_confidence": float(prediction["confidence"]),
            "candidate_roles": [
                {"role": role, "probability": float(value), "source": "rule"}
                for role, value in sorted(prediction["scores"].items())
            ],
            "techniques": ["UNKNOWN"],
            "note_ids": [note["note_id"]],
            "onset": note["onset"],
            "duration": note["duration"],
            "pitch": note["pitch"],
        })

    now = datetime.now(timezone.utc).isoformat()
    return {
        "schema_version": SCHEMA_VERSION,
        "song_id": segment_id,
        "title": segment_id,
        "audio_path": audio_path,
        "duration": duration,
        "tempo": note_data.get("tempo"),
        "time_signature": note_data.get("time_signature"),
        "tracks": [
            {"track_id": track["track_id"], "name": track.get("name") or track["track_id"], "instrument": None}
            for track in note_data.get("tracks", [])
        ],
        "voice_streams": [],
        "themes": [],
        "segments": [{
            "segment_id": "seg_0001",
            "start": 0.0,
            "end": duration,
            "section": None,
            "no_unique_primary": False,
            "voices": voices,
            "notes": f"machine prediction from baseline {baseline}; not a human label",
        }],
        "handoffs": [],
        "silver_metadata": {
            "baseline": baseline,
            "generated_at": now,
            "params": params or {},
            "note_count": len(notes),
        },
        "annotation": {
            "status": "draft",
            "annotator": f"role_model:{baseline}",
            "created_at": now,
            "updated_at": now,
            "version": 1,
        },
    }


def validated(annotation: dict[str, Any]) -> dict[str, Any]:
    """Raise unless the annotation passes schema validation.

    An unvalidated prediction file is worse than none: it would be discovered
    only when the annotation tool refuses to open it.
    """
    try:
        validate_role_annotation(annotation)
    except ValidationError as exc:
        raise ValidationError(f"generated annotation failed schema validation: {exc}") from exc
    return annotation
