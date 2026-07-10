#!/usr/bin/env python
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.annotation.consistency import check_annotation_consistency
from src.schemas.validation import load_json


def main() -> int:
    parser = argparse.ArgumentParser(description="Check Phase 1 annotation consistency.")
    parser.add_argument("annotation")
    parser.add_argument("--features", default=None)
    parser.add_argument("--gold", action="store_true", help="Apply stricter Gold-export warnings")
    parser.add_argument("--out", default=None)
    args = parser.parse_args()
    data = load_json(args.annotation)
    features = load_json(args.features) if args.features else None
    report = check_annotation_consistency(data, features=features, gold=args.gold)
    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

