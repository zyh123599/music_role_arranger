#!/usr/bin/env python
"""Merge paired melody/accomp MIDI files into one two-track segment MIDI.

The Animenz processed directory stores each song as two split single-track
files (`*_melody.mid`, `*_accomp.mid`). Role annotation needs the full
texture, so this script clips both files to the same time window and writes
one MIDI with a `melody` track and an `accomp` track. The split origin is a
weak prior only, not a Gold label.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pretty_midi


def clip_instrument_notes(source: pretty_midi.PrettyMIDI, start: float, end: float) -> list[pretty_midi.Note]:
    notes = []
    for inst in source.instruments:
        if inst.is_drum:
            continue
        for note in inst.notes:
            if note.end <= start or note.start >= end:
                continue
            notes.append(
                pretty_midi.Note(
                    velocity=note.velocity,
                    pitch=note.pitch,
                    start=max(note.start, start) - start,
                    end=min(note.end, end) - start,
                )
            )
    notes.sort(key=lambda n: (n.start, n.pitch))
    return notes


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--melody", required=True)
    parser.add_argument("--accomp", required=True)
    parser.add_argument("--start", type=float, required=True)
    parser.add_argument("--end", type=float, required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--report", default=None, help="Optional JSON report path.")
    args = parser.parse_args()

    if args.end <= args.start:
        print("ERROR: --end must be greater than --start.", file=sys.stderr)
        return 2

    melody_pm = pretty_midi.PrettyMIDI(args.melody)
    accomp_pm = pretty_midi.PrettyMIDI(args.accomp)
    tempo = melody_pm.estimate_tempo() if melody_pm.instruments else 120.0

    merged = pretty_midi.PrettyMIDI(initial_tempo=tempo)
    counts = {}
    for name, pm in (("melody", melody_pm), ("accomp", accomp_pm)):
        inst = pretty_midi.Instrument(program=0, name=name)
        inst.notes = clip_instrument_notes(pm, args.start, args.end)
        counts[name] = len(inst.notes)
        merged.instruments.append(inst)

    if counts["melody"] == 0 and counts["accomp"] == 0:
        print("ERROR: no notes fall inside the requested window.", file=sys.stderr)
        return 2

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    merged.write(str(out))

    report = {
        "melody_source": str(Path(args.melody).resolve()),
        "accomp_source": str(Path(args.accomp).resolve()),
        "window": {"start": args.start, "end": args.end},
        "note_counts": counts,
        "output": str(out.resolve()),
        "label_policy": "melody/accomp track split is a weak prior, not Gold.",
    }
    if args.report:
        Path(args.report).parent.mkdir(parents=True, exist_ok=True)
        Path(args.report).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
