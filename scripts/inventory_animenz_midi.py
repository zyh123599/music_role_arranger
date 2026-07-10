#!/usr/bin/env python
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from statistics import mean
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.media.ingest import sha256_file
from src.media.midi_parser import MidiIngestError, parse_midi


def midi_files(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in {".mid", ".midi"})


def active_note_stats(notes: list[dict[str, Any]], duration: float) -> dict[str, float]:
    if not notes or duration <= 0:
        return {"polyphony_avg": 0.0, "polyphony_max": 0.0, "note_density": 0.0}
    events: list[tuple[float, int]] = []
    for note in notes:
        start = float(note["onset"])
        end = start + float(note["duration"])
        events.append((start, 1))
        events.append((end, -1))
    events.sort(key=lambda x: (x[0], -x[1]))
    active = 0
    prev = 0.0
    weighted = 0.0
    max_active = 0
    for t, delta in events:
        if t > prev:
            weighted += active * (t - prev)
            prev = t
        active += delta
        max_active = max(max_active, active)
    return {
        "polyphony_avg": weighted / duration,
        "polyphony_max": float(max_active),
        "note_density": len(notes) / duration,
    }


def inventory_one(path: Path, root: Path) -> dict[str, Any]:
    try:
        parsed = parse_midi(path, song_id=path.stem)
        notes = parsed["note_events"]
        pitches = [int(n["pitch"]) for n in notes]
        stats = active_note_stats(notes, float(parsed["duration"] or 0.0))
        return {
            "status": "ok",
            "path": str(path),
            "relative_path": str(path.relative_to(root)),
            "file_name": path.name,
            "stem": path.stem,
            "size_bytes": path.stat().st_size,
            "sha256": sha256_file(path),
            "duration": parsed["duration"],
            "track_count": len(parsed["tracks"]),
            "tempo": parsed["tempo"],
            "time_signature": parsed["time_signature"],
            "note_count": len(notes),
            "pitch_min": min(pitches) if pitches else None,
            "pitch_max": max(pitches) if pitches else None,
            "pitch_range": (max(pitches) - min(pitches)) if pitches else 0,
            "polyphony_avg": stats["polyphony_avg"],
            "polyphony_max": stats["polyphony_max"],
            "note_density": stats["note_density"],
            "track_note_counts": json.dumps({t["track_id"]: t["note_count"] for t in parsed["tracks"]}, ensure_ascii=False),
        }
    except (MidiIngestError, OSError, ValueError) as exc:
        return {
            "status": "error",
            "path": str(path),
            "relative_path": str(path.relative_to(root)),
            "file_name": path.name,
            "stem": path.stem,
            "size_bytes": path.stat().st_size if path.exists() else None,
            "error": str(exc),
        }


def write_csv(rows: list[dict[str, Any]], out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    fields = sorted({key for row in rows for key in row.keys()})
    with out.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="Inventory Animenz processed MIDI files.")
    parser.add_argument("--input-root", default="/mnt/sdb/gm/zyh/music/data/animenz_processed")
    parser.add_argument("--out-csv", default="outputs/phase1_annotation/animenz_midi_inventory.csv")
    parser.add_argument("--out-json", default="outputs/phase1_annotation/animenz_midi_inventory.json")
    args = parser.parse_args()
    root = Path(args.input_root)
    files = midi_files(root)
    rows = [inventory_one(path, root) for path in files]
    ok_rows = [r for r in rows if r.get("status") == "ok"]
    summary = {
        "input_root": str(root),
        "midi_count": len(files),
        "ok_count": len(ok_rows),
        "error_count": len(rows) - len(ok_rows),
        "total_duration": sum(float(r.get("duration") or 0.0) for r in ok_rows),
        "total_notes": sum(int(r.get("note_count") or 0) for r in ok_rows),
        "avg_note_density": mean([float(r["note_density"]) for r in ok_rows]) if ok_rows else 0.0,
        "rows": rows,
    }
    write_csv(rows, Path(args.out_csv))
    out_json = Path(args.out_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "rows"}, indent=2, ensure_ascii=False))
    return 0 if summary["error_count"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())

