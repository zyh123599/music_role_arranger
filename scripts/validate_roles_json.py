#!/usr/bin/env python3
"""Validate a roles.json file against the local schema.

This intentionally avoids a hard dependency on `jsonschema` so the Phase 0-B
checks can run in the minimal `lead_inst` environment.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROLE_SET = {
    "PRIMARY_MELODY",
    "COUNTER_MELODY",
    "ACCOMPANIMENT",
    "BASS",
    "ORNAMENT",
    "FILL_TRANSITION",
    "AMBIGUOUS_NONE",
}


def validate_roles(path: Path, schema_path: Path = ROOT / "schemas/roles.schema.json") -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    errors = []
    for key in ["schema_version", "source", "song_id", "time_unit", "tracks", "segments"]:
        if key not in data:
            errors.append(f"missing top-level key: {key}")
    if data.get("time_unit") != "seconds":
        errors.append("time_unit must be 'seconds'")
    if not isinstance(data.get("tracks", []), list):
        errors.append("tracks must be a list")
    if not isinstance(data.get("segments", []), list):
        errors.append("segments must be a list")
    for i, track in enumerate(data.get("tracks", [])):
        for key in ["track_id", "name", "instrument"]:
            if key not in track:
                errors.append(f"tracks[{i}] missing {key}")
    for i, seg in enumerate(data.get("segments", [])):
        for key in ["start", "end", "roles"]:
            if key not in seg:
                errors.append(f"segments[{i}] missing {key}")
        if "start" in seg and "end" in seg and not (isinstance(seg["start"], (int, float)) and isinstance(seg["end"], (int, float)) and seg["end"] >= seg["start"]):
            errors.append(f"segments[{i}] invalid start/end")
        if not isinstance(seg.get("roles", []), list):
            errors.append(f"segments[{i}].roles must be a list")
            continue
        for j, role in enumerate(seg.get("roles", [])):
            for key in ["stream_id", "track_id", "role", "confidence"]:
                if key not in role:
                    errors.append(f"segments[{i}].roles[{j}] missing {key}")
            if role.get("role") not in ROLE_SET:
                errors.append(f"segments[{i}].roles[{j}] invalid role {role.get('role')!r}")
            conf = role.get("confidence")
            if not isinstance(conf, (int, float)) or not (0 <= conf <= 1):
                errors.append(f"segments[{i}].roles[{j}] invalid confidence")
    if errors:
        msg = "\n".join(errors[:20])
        raise SystemExit(f"roles.json schema validation failed:\n{msg}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("roles_json", type=Path)
    parser.add_argument("--schema", type=Path, default=ROOT / "schemas/roles.schema.json")
    args = parser.parse_args()
    validate_roles(args.roles_json, args.schema)
    print(f"OK {args.roles_json}")


if __name__ == "__main__":
    main()
