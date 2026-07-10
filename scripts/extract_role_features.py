#!/usr/bin/env python
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.features.role_features import extract_features_from_analysis, load_note_json


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract rule/statistical role features from music analysis JSON.")
    parser.add_argument("--input", required=True, help="music_analysis JSON with track note events")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    features = extract_features_from_analysis(load_note_json(args.input))
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(features, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

