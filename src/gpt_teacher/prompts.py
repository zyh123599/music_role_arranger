from __future__ import annotations

import json
from typing import Any

from src.schemas.constants import HANDOFF_TYPES, REASON_CODES, ROLES

PROMPT_VERSION = "phase1_role_teacher_v0.1"

SYSTEM_PROMPT = """You are a music role annotation assistant. You only suggest labels for human review.
Return JSON only. Do not invent labels, roles, techniques, handoff types, or reason codes."""


def build_user_prompt(context: dict[str, Any]) -> str:
    allowed = {
        "roles": ROLES,
        "handoff_types": HANDOFF_TYPES,
        "reason_codes": REASON_CODES,
        "output_schema": {
            "primary_candidates": [{"voice_id": "string", "probability": "0..1"}],
            "role_assignments": [{"voice_id": "string", "role": "allowed role", "probability": "0..1"}],
            "handoff": {
                "occurred": "boolean",
                "source_voice": "string or null",
                "target_voice": "string or null",
                "handoff_type": "allowed handoff type or null",
                "confidence": "0..1 or null"
            },
            "reason_codes": ["allowed reason code"],
            "needs_human_review": "boolean"
        }
    }
    return (
        "Judge the musical role of each candidate voice for this segment. "
        "Allow multiple primary melodies, no unique primary melody, ambiguity, and handoffs. "
        "Separate GPT suggestions from human labels; never overwrite human labels.\n\n"
        "Allowed labels and output contract:\n"
        f"{json.dumps(allowed, indent=2, ensure_ascii=False)}\n\n"
        "Structured context:\n"
        f"{json.dumps(context, indent=2, ensure_ascii=False)}\n\n"
        "Return one JSON object matching the output contract."
    )


MOCK_RESPONSE = {
    "primary_candidates": [
        {
            "voice_id": "violin_1",
            "probability": 0.78
        }
    ],
    "role_assignments": [
        {
            "voice_id": "violin_1",
            "role": "PRIMARY_MELODY",
            "probability": 0.78
        },
        {
            "voice_id": "piano_lower_1",
            "role": "ACCOMPANIMENT",
            "probability": 0.83
        }
    ],
    "handoff": {
        "occurred": False,
        "source_voice": None,
        "target_voice": None,
        "handoff_type": None,
        "confidence": None
    },
    "reason_codes": [
        "THEME_CONTINUITY",
        "PHRASE_INDEPENDENCE",
        "ARPEGGIO_AS_ACCOMPANIMENT"
    ],
    "needs_human_review": False
}

