#!/usr/bin/env python
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.media.midi_parser import MidiIngestError, ingest_midi


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ingest local MIDI into Hard Set note-events layout.")
    parser.add_argument("--input", required=True)
    parser.add_argument("--song-id", required=True)
    parser.add_argument("--output-root", default="data/hard_set")
    parser.add_argument("--source", default=None)
    parser.add_argument("--license", default=None)
    parser.add_argument("--soundfont", default=None)
    args = parser.parse_args(argv)
    try:
        manifest = ingest_midi(
            Path(args.input),
            args.song_id,
            Path(args.output_root),
            source=args.source,
            license_text=args.license,
            soundfont=args.soundfont,
        )
    except MidiIngestError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(manifest, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

