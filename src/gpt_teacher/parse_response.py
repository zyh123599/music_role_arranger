from __future__ import annotations

import json
from typing import Any

from src.schemas.validation import ValidationError, validate_gpt_role_judgement


class GPTParseError(ValueError):
    pass


def parse_gpt_role_response(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise GPTParseError(f"Malformed JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise GPTParseError("GPT response must be a JSON object")
    try:
        validate_gpt_role_judgement(data)
    except ValidationError as exc:
        raise GPTParseError(str(exc)) from exc
    return data

