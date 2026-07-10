"""Small user preferences (annotator name, last opened segment, language).

Stored outside the repository so nothing lands in version control and no new
directory appears in the project tree.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


def prefs_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "music_role_arranger" / "ui_prefs.json"


def load_prefs() -> dict[str, Any]:
    path = prefs_path()
    if not path.exists():
        return {}
    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def save_prefs(**values: Any) -> None:
    """Merge ``values`` into the stored preferences. Never raises."""
    path = prefs_path()
    merged = load_prefs()
    merged.update({k: v for k, v in values.items() if v is not None})
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(merged, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        tmp.replace(path)
    except OSError:
        pass
