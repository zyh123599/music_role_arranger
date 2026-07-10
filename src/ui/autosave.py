"""Autosave a draft without touching the version history.

``storage.save_annotation_versioned`` bumps ``annotation.version`` and copies a
timestamped backup into ``history/`` on every call. Running that once per
wizard step would inflate the version number and litter the history, so the
per-step autosave writes the file in place and leaves version/history alone.
An explicit save still goes through ``save_annotation_versioned``.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.schemas.validation import ValidationError, validate_role_annotation


class AutosaveSkipped(Exception):
    """Raised when a draft is not yet schema-valid, so nothing was written."""


def autosave_draft(data: dict[str, Any], path: str | Path) -> str:
    """Atomically write ``data`` to ``path``; return the local save time.

    Only ``annotation.updated_at`` is modified. ``version`` and ``history/``
    are left untouched.
    """
    try:
        validate_role_annotation(data)
    except ValidationError as exc:
        raise AutosaveSkipped(str(exc)) from exc

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    data.setdefault("annotation", {})["updated_at"] = datetime.now(timezone.utc).isoformat()
    tmp = target.with_suffix(target.suffix + ".autosave.tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(target)
    return datetime.now().strftime("%H:%M:%S")
