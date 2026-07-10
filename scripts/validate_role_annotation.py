#!/usr/bin/env python
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.schemas.validation import ValidationError, load_json, validate_role_annotation


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a Phase 1 role annotation JSON file.")
    parser.add_argument("json_file", help="Annotation JSON path")
    args = parser.parse_args()

    try:
        data = load_json(args.json_file)
        validate_role_annotation(data)
    except (OSError, ValueError, ValidationError) as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1
    print(f"OK: {args.json_file}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

