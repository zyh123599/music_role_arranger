"""The seven-step annotation wizard: step metadata, completion and navigation.

Step 4 keeps role, techniques and theme together on purpose. The schema's
``segment_voice`` requires role, role_confidence and techniques on one object,
so splitting them across separate wizard steps would mean carrying a
half-built record between steps.
"""
from __future__ import annotations

from typing import Any, Callable

from src.ui.i18n import t

# (step_id, optional)
STEPS: tuple[tuple[str, bool], ...] = (
    ("select", False),
    ("listen", False),
    ("voices", False),
    ("annotate", False),
    ("handoff", True),
    ("check", False),
    ("save", False),
)

STEP_IDS = [step_id for step_id, _ in STEPS]
OPTIONAL_STEPS = {step_id for step_id, optional in STEPS if optional}


def _complete_select(data: dict, ctx: dict) -> bool:
    return bool(data.get("song_id"))


def _complete_listen(data: dict, ctx: dict) -> bool:
    return bool(ctx.get("note_data")) or bool(ctx.get("audio_available"))


def _complete_voices(data: dict, ctx: dict) -> bool:
    return len(data.get("voice_streams", [])) >= 1


def _complete_annotate(data: dict, ctx: dict) -> bool:
    return len(data.get("segments", [])) >= 1


def _complete_handoff(data: dict, ctx: dict) -> bool:
    return len(data.get("handoffs", [])) >= 1


def _complete_check(data: dict, ctx: dict) -> bool:
    report = ctx.get("report")
    return bool(report) and not report.get("errors")


def _complete_save(data: dict, ctx: dict) -> bool:
    return bool(ctx.get("saved_once"))


PREDICATES: dict[str, Callable[[dict, dict], bool]] = {
    "select": _complete_select,
    "listen": _complete_listen,
    "voices": _complete_voices,
    "annotate": _complete_annotate,
    "handoff": _complete_handoff,
    "check": _complete_check,
    "save": _complete_save,
}


def step_name(step_id: str, lang: str | None = None) -> str:
    return t(f"wizard.step.{step_id}.name", lang=lang)


def step_status(data: dict[str, Any], ctx: dict[str, Any]) -> dict[str, bool]:
    return {step_id: PREDICATES[step_id](data, ctx) for step_id in STEP_IDS}


def required_incomplete(status: dict[str, bool], upto: str | None = None) -> list[str]:
    """Required steps that are still incomplete, optionally only before ``upto``."""
    limit = STEP_IDS.index(upto) if upto in STEP_IDS else len(STEP_IDS)
    return [
        step_id
        for step_id in STEP_IDS[:limit]
        if step_id not in OPTIONAL_STEPS and not status.get(step_id, False)
    ]


def progress_fraction(status: dict[str, bool]) -> float:
    done = sum(1 for step_id in STEP_IDS if status.get(step_id))
    return done / len(STEP_IDS)


def completed_count(status: dict[str, bool]) -> int:
    return sum(1 for step_id in STEP_IDS if status.get(step_id))
