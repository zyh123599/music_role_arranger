"""CLI: run a baseline over one ingested segment and write it to the Silver layer.

    PYTHONPATH=src python -m role_model.predict --baseline b0 --segment <id>

Silver output never lands in the Gold directory; the two are kept apart by
`export_annotation_dataset.py`'s separation policy and nothing here changes it.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from role_model import b0_highest, b1_rules
from role_model.emit import build_annotation, validated
from role_model.notes import ROOT, load_note_events, prepare_notes
from src.schemas.validation import ValidationError

SILVER_DIR = ROOT / "data/annotations_silver"


def run(segment_id: str, baseline: str, ambiguous_margin: float, split_bass: bool) -> dict:
    note_data = load_note_events(segment_id)
    notes = prepare_notes(note_data)
    if not notes:
        raise SystemExit(f"segment '{segment_id}' has no note events")

    if baseline == "b0":
        predictions = b0_highest.predict(notes, split_bass=split_bass)
        params = {"top_voice_threshold": b0_highest.TOP_VOICE_THRESHOLD, "split_bass": split_bass}
    else:
        predictions = b1_rules.predict(notes, ambiguous_margin=ambiguous_margin)
        params = {"ambiguous_margin": ambiguous_margin, "context_window": b1_rules.CONTEXT_WINDOW}

    annotation = build_annotation(segment_id, note_data, notes, predictions, baseline, params)
    return validated(annotation)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Predict note-level roles with a rule baseline.")
    parser.add_argument("--baseline", required=True, choices=["b0", "b1"])
    parser.add_argument("--segment", required=True, help="segment id under data/hard_set/note_events/")
    parser.add_argument("--out", type=Path, default=None, help="output path (default: Silver layer)")
    parser.add_argument("--ambiguous-margin", type=float, default=b1_rules.DEFAULT_AMBIGUOUS_MARGIN)
    parser.add_argument("--b0-split-bass", action="store_true", help="B0 also labels the bottom voice BASS")
    args = parser.parse_args(argv)

    try:
        annotation = run(args.segment, args.baseline, args.ambiguous_margin, args.b0_split_bass)
    except (FileNotFoundError, ValidationError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    out_path = args.out or SILVER_DIR / f"{args.segment}.{args.baseline}.role_annotation.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(annotation, f, ensure_ascii=False, indent=2)
        f.write("\n")

    counts: dict[str, int] = {}
    for voice in annotation["segments"][0]["voices"]:
        counts[voice["role"]] = counts.get(voice["role"], 0) + 1
    summary = ", ".join(f"{role}={count}" for role, count in sorted(counts.items()))
    print(f"wrote {out_path} ({len(annotation['segments'][0]['voices'])} notes: {summary})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
