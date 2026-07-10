from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.schemas.validation import validate_role_annotation


def utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def empty_annotation(song_id: str, audio_path: str = "", duration: float = 0.0) -> dict[str, Any]:
    now = datetime.now(timezone.utc).isoformat()
    return {
        "schema_version": "1.0.0",
        "song_id": song_id,
        "title": song_id,
        "audio_path": audio_path,
        "duration": float(duration),
        "time_signature": None,
        "tempo": None,
        "tracks": [],
        "voice_streams": [],
        "themes": [],
        "segments": [],
        "handoffs": [],
        "annotation": {
            "status": "draft",
            "annotator": None,
            "created_at": now,
            "updated_at": now,
            "version": 1,
        },
    }


def load_annotation(path: str | Path) -> dict[str, Any]:
    with Path(path).open("r", encoding="utf-8") as f:
        data = json.load(f)
    validate_role_annotation(data)
    return data


def save_annotation_versioned(data: dict[str, Any], output_path: str | Path, validate: bool = True) -> Path:
    if validate:
        validate_role_annotation(data)
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        history = path.parent / "history"
        history.mkdir(parents=True, exist_ok=True)
        backup = history / f"{path.stem}.{utc_stamp()}{path.suffix}"
        shutil.copy2(path, backup)
        current_version = int(data.get("annotation", {}).get("version") or 1)
        data.setdefault("annotation", {})["version"] = current_version + 1
    data.setdefault("annotation", {})["updated_at"] = datetime.now(timezone.utc).isoformat()
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)
    return path

