from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.schemas.constants import HANDOFF_TYPES, REASON_CODES, ROLES, TECHNIQUES, THEME_VARIANTS


class ValidationError(ValueError):
    pass


def load_json(path: str | Path) -> dict[str, Any]:
    with Path(path).open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValidationError("top-level JSON value must be an object")
    return data


def _require(obj: dict[str, Any], keys: list[str], where: str) -> None:
    for key in keys:
        if key not in obj:
            raise ValidationError(f"{where}: missing required field '{key}'")


def _num(value: Any, where: str, min_value: float | None = None, max_value: float | None = None) -> float:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise ValidationError(f"{where}: expected number")
    out = float(value)
    if min_value is not None and out < min_value:
        raise ValidationError(f"{where}: value {out} < {min_value}")
    if max_value is not None and out > max_value:
        raise ValidationError(f"{where}: value {out} > {max_value}")
    return out


def _str(value: Any, where: str, allow_empty: bool = False) -> str:
    if not isinstance(value, str):
        raise ValidationError(f"{where}: expected string")
    if not allow_empty and not value:
        raise ValidationError(f"{where}: empty string is not allowed")
    return value


def _list(value: Any, where: str) -> list[Any]:
    if not isinstance(value, list):
        raise ValidationError(f"{where}: expected array")
    return value


def validate_role_annotation(data: dict[str, Any]) -> None:
    _require(data, ["schema_version", "song_id", "audio_path", "duration", "segments"], "$")
    _str(data["schema_version"], "$.schema_version")
    _str(data["song_id"], "$.song_id")
    _str(data["audio_path"], "$.audio_path", allow_empty=True)
    _num(data["duration"], "$.duration", 0)

    track_ids: set[str] = set()
    for i, track in enumerate(_list(data.get("tracks", []), "$.tracks")):
        _require(track, ["track_id", "name"], f"$.tracks[{i}]")
        track_ids.add(_str(track["track_id"], f"$.tracks[{i}].track_id"))

    voice_ids: set[str] = set()
    for i, voice in enumerate(_list(data.get("voice_streams", []), "$.voice_streams")):
        _require(voice, ["voice_id", "track_id"], f"$.voice_streams[{i}]")
        voice_ids.add(_str(voice["voice_id"], f"$.voice_streams[{i}].voice_id"))
        track_id = _str(voice["track_id"], f"$.voice_streams[{i}].track_id")
        if track_ids and track_id not in track_ids:
            raise ValidationError(f"$.voice_streams[{i}].track_id: unknown track '{track_id}'")

    for i, theme in enumerate(_list(data.get("themes", []), "$.themes")):
        _require(theme, ["theme_id", "first_start"], f"$.themes[{i}]")
        _str(theme["theme_id"], f"$.themes[{i}].theme_id")
        _num(theme["first_start"], f"$.themes[{i}].first_start", 0)
        variant = theme.get("variant", "UNKNOWN")
        if variant not in THEME_VARIANTS:
            raise ValidationError(f"$.themes[{i}].variant: illegal value '{variant}'")

    for i, segment in enumerate(_list(data["segments"], "$.segments")):
        where = f"$.segments[{i}]"
        _require(segment, ["segment_id", "start", "end", "voices"], where)
        start = _num(segment["start"], f"{where}.start", 0)
        end = _num(segment["end"], f"{where}.end", 0)
        if end <= start:
            raise ValidationError(f"{where}: end must be greater than start")
        for j, voice in enumerate(_list(segment["voices"], f"{where}.voices")):
            vwhere = f"{where}.voices[{j}]"
            _require(voice, ["voice_id", "track_id", "role", "role_confidence", "techniques"], vwhere)
            vid = _str(voice["voice_id"], f"{vwhere}.voice_id")
            if voice_ids and vid not in voice_ids:
                raise ValidationError(f"{vwhere}.voice_id: unknown voice '{vid}'")
            track_id = _str(voice["track_id"], f"{vwhere}.track_id")
            if track_ids and track_id not in track_ids:
                raise ValidationError(f"{vwhere}.track_id: unknown track '{track_id}'")
            role = _str(voice["role"], f"{vwhere}.role")
            if role not in ROLES:
                raise ValidationError(f"{vwhere}.role: illegal value '{role}'")
            _num(voice["role_confidence"], f"{vwhere}.role_confidence", 0, 1)
            for k, cand in enumerate(_list(voice.get("candidate_roles", []), f"{vwhere}.candidate_roles")):
                _require(cand, ["role", "probability"], f"{vwhere}.candidate_roles[{k}]")
                if cand["role"] not in ROLES:
                    raise ValidationError(f"{vwhere}.candidate_roles[{k}].role: illegal value '{cand['role']}'")
                _num(cand["probability"], f"{vwhere}.candidate_roles[{k}].probability", 0, 1)
            for k, technique in enumerate(_list(voice["techniques"], f"{vwhere}.techniques")):
                if technique not in TECHNIQUES:
                    raise ValidationError(f"{vwhere}.techniques[{k}]: illegal value '{technique}'")
            for source in ("gpt_suggestion", "model_suggestion", "human_final"):
                suggestion = voice.get(source)
                if suggestion is None:
                    continue
                if not isinstance(suggestion, dict):
                    raise ValidationError(f"{vwhere}.{source}: expected object")
                if "role" in suggestion and suggestion["role"] not in ROLES:
                    raise ValidationError(f"{vwhere}.{source}.role: illegal value '{suggestion['role']}'")
                if "confidence" in suggestion:
                    _num(suggestion["confidence"], f"{vwhere}.{source}.confidence", 0, 1)

    for i, handoff in enumerate(_list(data.get("handoffs", []), "$.handoffs")):
        where = f"$.handoffs[{i}]"
        _require(handoff, ["source_voice", "target_voice", "start_time", "handoff_type", "confidence"], where)
        _str(handoff["source_voice"], f"{where}.source_voice")
        _str(handoff["target_voice"], f"{where}.target_voice")
        _num(handoff["start_time"], f"{where}.start_time", 0)
        if handoff["handoff_type"] not in HANDOFF_TYPES:
            raise ValidationError(f"{where}.handoff_type: illegal value '{handoff['handoff_type']}'")
        _num(handoff["confidence"], f"{where}.confidence", 0, 1)


def validate_gpt_role_judgement(data: dict[str, Any]) -> None:
    _require(data, ["primary_candidates", "role_assignments", "handoff", "reason_codes", "needs_human_review"], "$")
    for i, candidate in enumerate(_list(data["primary_candidates"], "$.primary_candidates")):
        _require(candidate, ["voice_id", "probability"], f"$.primary_candidates[{i}]")
        _str(candidate["voice_id"], f"$.primary_candidates[{i}].voice_id")
        _num(candidate["probability"], f"$.primary_candidates[{i}].probability", 0, 1)
    for i, assignment in enumerate(_list(data["role_assignments"], "$.role_assignments")):
        _require(assignment, ["voice_id", "role", "probability"], f"$.role_assignments[{i}]")
        _str(assignment["voice_id"], f"$.role_assignments[{i}].voice_id")
        if assignment["role"] not in ROLES:
            raise ValidationError(f"$.role_assignments[{i}].role: illegal value '{assignment['role']}'")
        _num(assignment["probability"], f"$.role_assignments[{i}].probability", 0, 1)
    if not isinstance(data["handoff"], dict):
        raise ValidationError("$.handoff: expected object")
    if "occurred" not in data["handoff"] or not isinstance(data["handoff"]["occurred"], bool):
        raise ValidationError("$.handoff.occurred: expected boolean")
    if data["handoff"].get("handoff_type") is not None and data["handoff"]["handoff_type"] not in HANDOFF_TYPES:
        raise ValidationError(f"$.handoff.handoff_type: illegal value '{data['handoff']['handoff_type']}'")
    for i, reason in enumerate(_list(data["reason_codes"], "$.reason_codes")):
        if reason not in REASON_CODES:
            raise ValidationError(f"$.reason_codes[{i}]: illegal value '{reason}'")
    if not isinstance(data["needs_human_review"], bool):
        raise ValidationError("$.needs_human_review: expected boolean")

