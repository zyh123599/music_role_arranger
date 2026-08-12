from __future__ import annotations

from collections import Counter
from typing import Any

from src.schemas.validation import ValidationError, validate_role_annotation


def _overlap(a0: float, a1: float, b0: float, b1: float) -> bool:
    return max(a0, b0) < min(a1, b1)


def check_annotation_consistency(data: dict[str, Any], features: dict[str, Any] | None = None, gold: bool = False) -> dict[str, Any]:
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []

    try:
        validate_role_annotation(data)
    except ValidationError as exc:
        errors.append({"code": "SCHEMA_INVALID", "message": str(exc)})
        return {"ok": False, "errors": errors, "warnings": warnings}

    voice_ids = {v["voice_id"] for v in data.get("voice_streams", [])}
    feature_by_voice = {f.get("voice_id"): f for f in (features or {}).get("voice_features", [])}
    segments = sorted(data.get("segments", []), key=lambda s: (float(s["start"]), float(s["end"])))

    duration = data.get("duration")
    duration = float(duration) if isinstance(duration, (int, float)) and duration > 0 else None

    for i, seg in enumerate(segments):
        # A window reaching past the audio labels silence. Nothing else caught
        # this: the schema bounds start/end at 0 but not at the clip length.
        if duration is not None and float(seg["end"]) > duration + 0.05:
            warnings.append({"code": "SEGMENT_BEYOND_DURATION", "message": f"{seg['segment_id']} ends at {seg['end']}s but the audio is {duration}s"})
        if i > 0:
            prev = segments[i - 1]
            if float(seg["start"]) < float(prev["end"]):
                warnings.append({"code": "SEGMENT_OVERLAP", "message": f"{prev['segment_id']} overlaps {seg['segment_id']}"})
            elif float(seg["start"]) > float(prev["end"]):
                warnings.append({"code": "SEGMENT_GAP", "message": f"gap between {prev['segment_id']} and {seg['segment_id']}"})

        roles_by_voice: dict[str, list[str]] = {}
        primary_voices = []
        for voice in seg.get("voices", []):
            vid = voice["voice_id"]
            roles_by_voice.setdefault(vid, []).append(voice["role"])
            if voice["role"] == "PRIMARY_MELODY":
                primary_voices.append(voice)
            conf = voice.get("role_confidence")
            if not isinstance(conf, (int, float)) or not (0 <= conf <= 1):
                errors.append({"code": "BAD_CONFIDENCE", "message": f"{seg['segment_id']}:{vid} role_confidence outside 0..1"})
            if voice.get("human_final") and voice.get("gpt_suggestion"):
                if voice["human_final"].get("role") != voice["role"] and voice["gpt_suggestion"].get("role") == voice["role"]:
                    warnings.append({"code": "GPT_MAY_HAVE_OVERWRITTEN_HUMAN", "message": f"{seg['segment_id']}:{vid} final role equals GPT suggestion but not human_final"})
            techniques = voice.get("techniques") or []
            # Ruled 2026-08-12: OTHER means "recognised but unlisted", so it is
            # only distinguishable from UNKNOWN when the annotator says what it
            # was. Enforced here rather than in the schema, which is frozen.
            if "OTHER" in techniques and not (voice.get("notes") or "").strip():
                warnings.append({"code": "TECHNIQUE_OTHER_WITHOUT_NOTES", "message": f"{seg['segment_id']}:{vid} uses OTHER with no notes"})
            # Ruled 2026-08-12: UNKNOWN means "could not tell", which cannot
            # coexist with a technique that was told.
            if "UNKNOWN" in techniques and len(set(techniques)) > 1:
                others = sorted(set(techniques) - {"UNKNOWN"})
                warnings.append({"code": "TECHNIQUE_UNKNOWN_NOT_EXCLUSIVE", "message": f"{seg['segment_id']}:{vid} pairs UNKNOWN with {others}"})
            if voice.get("temporary_register_crossing") and feature_by_voice.get(vid):
                feat = feature_by_voice[vid]
                if not feat.get("temporary_register_crossing") and (feat.get("pitch_range") or 0) < 12:
                    warnings.append({"code": "REGISTER_CROSSING_FEATURE_MISMATCH", "message": f"{seg['segment_id']}:{vid} marked crossing but features do not support it"})

        for vid, roles in roles_by_voice.items():
            counts = Counter(roles)
            if len(set(roles)) > 1:
                errors.append({"code": "VOICE_ROLE_CONFLICT", "message": f"{seg['segment_id']}:{vid} has multiple roles in same segment: {sorted(set(roles))}"})
            if counts["PRIMARY_MELODY"] > 1:
                warnings.append({"code": "DUPLICATE_PRIMARY_FOR_VOICE", "message": f"{seg['segment_id']}:{vid} repeated as PRIMARY_MELODY"})

        if not primary_voices and not seg.get("no_unique_primary"):
            warnings.append({"code": "NO_PRIMARY_NOT_MARKED", "message": f"{seg['segment_id']} has no PRIMARY_MELODY; mark no_unique_primary if intentional"})
        if len(primary_voices) > 1 and not all(v.get("shared_primary") for v in primary_voices):
            warnings.append({"code": "SHARED_PRIMARY_NOT_MARKED", "message": f"{seg['segment_id']} has multiple PRIMARY_MELODY voices without shared_primary on all"})

        if gold:
            for voice in seg.get("voices", []):
                if voice.get("ambiguous") or voice.get("role") == "AMBIGUOUS_NONE":
                    warnings.append({"code": "GOLD_HAS_UNRESOLVED_AMBIGUITY", "message": f"{seg['segment_id']}:{voice['voice_id']} still ambiguous in Gold export"})
                if voice.get("role_confidence", 1) < 0.6:
                    warnings.append({"code": "GOLD_LOW_CONFIDENCE", "message": f"{seg['segment_id']}:{voice['voice_id']} confidence below 0.6"})

    segment_voice_theme: dict[tuple[str, str], str | None] = {}
    for seg in segments:
        for voice in seg.get("voices", []):
            segment_voice_theme[(seg["segment_id"], voice["voice_id"])] = voice.get("theme_id")

    for handoff in data.get("handoffs", []):
        source = handoff["source_voice"]
        target = handoff["target_voice"]
        if source not in voice_ids:
            errors.append({"code": "HANDOFF_SOURCE_UNKNOWN", "message": f"handoff source_voice does not exist: {source}"})
        if target not in voice_ids:
            errors.append({"code": "HANDOFF_TARGET_UNKNOWN", "message": f"handoff target_voice does not exist: {target}"})
        source_theme = None
        target_theme = None
        for seg in segments:
            if float(seg["start"]) <= float(handoff["start_time"]) <= float(seg["end"]):
                for voice in seg.get("voices", []):
                    if voice["voice_id"] == source:
                        source_theme = voice.get("theme_id")
                    if voice["voice_id"] == target:
                        target_theme = voice.get("theme_id")
        if handoff.get("theme_id") and source_theme and source_theme != handoff.get("theme_id"):
            warnings.append({"code": "HANDOFF_THEME_SOURCE_MISMATCH", "message": f"handoff theme differs from source voice theme: {source}"})
        if handoff.get("theme_id") and target_theme and target_theme != handoff.get("theme_id"):
            warnings.append({"code": "HANDOFF_THEME_TARGET_MISMATCH", "message": f"handoff theme differs from target voice theme: {target}"})

    return {"ok": not errors, "errors": errors, "warnings": warnings}

