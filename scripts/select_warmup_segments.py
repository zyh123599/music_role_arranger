#!/usr/bin/env python
"""List easy candidate windows to warm up on, excluding the Hard Set.

CAVEAT, and it is not a small one: the ``score`` these are sorted by is built
from `arpeggio_likelihood`, `inner_voice_complexity`, `ambiguity_likelihood`
and friends -- the same rule features B1 scores with. "Easiest by score" is
therefore close to "easiest for B1", so a good B1 result on these segments
proves the pipeline runs, not that B1 works. The real test is the Hard Set.

`note_count`, `polyphony` and `ambiguity_likelihood` are printed alongside so
a segment can be picked on grounds independent of that score: few notes and
thin texture are what actually make a first annotation tractable.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CANDIDATES = ROOT / "outputs/phase1_annotation/animenz_hard_segment_candidates.json"
HARD_SET_MANIFEST = ROOT / "data/hard_set/manifests/animenz_first_batch_candidates.json"
ANNOTATIONS_DIR = ROOT / "data/hard_set/annotations"
MERGE_REPORTS = ROOT / "data/hard_set/raw/inbox"


def claimed_windows() -> set[tuple[str, float, float]]:
    """Windows already merged and ingested, read from their merge reports.

    An ingested segment is renamed on the way in (``warmup_001_pokemon_medley``
    bears no resemblance to its source segment_id), so the annotations
    directory cannot identify what was already taken. The merge report records
    the source paths and the time window, which can.
    """
    claimed: set[tuple[str, float, float]] = set()
    if not MERGE_REPORTS.is_dir():
        return claimed
    for path in MERGE_REPORTS.glob("*.merge_report.json"):
        report = json.loads(path.read_text(encoding="utf-8"))
        window = report.get("window") or {}
        start, end = window.get("start"), window.get("end")
        if start is None or end is None:
            continue
        for key in ("melody_source", "accomp_source"):
            if report.get(key):
                claimed.add((report[key], float(start), float(end)))
    return claimed


def sibling_stem(stem: str) -> str | None:
    """The other half of an Animenz melody/accomp pair."""
    for suffix, other in (("_melody", "_accomp"), ("_accomp", "_melody")):
        if stem.endswith(suffix):
            return stem[: -len(suffix)] + other
    return None


def hard_set_segment_ids() -> set[str]:
    """Every candidate already claimed by the Hard Set or already ingested."""
    excluded: set[str] = set()
    if HARD_SET_MANIFEST.is_file():
        manifest = json.loads(HARD_SET_MANIFEST.read_text(encoding="utf-8"))
        entries = manifest if isinstance(manifest, list) else manifest.get("samples", [])
        for entry in entries:
            if isinstance(entry, dict) and entry.get("segment_id"):
                excluded.add(entry["segment_id"])
    if ANNOTATIONS_DIR.is_dir():
        for path in ANNOTATIONS_DIR.glob("*.role_annotation.json"):
            excluded.add(path.name.split(".role_annotation.json")[0])
    return excluded


def piece_of(segment_id: str) -> str:
    """Strip the trailing ``_<start>_<end>`` to get the arrangement it came from."""
    return segment_id.rsplit("_", 2)[0]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="List the easiest non-Hard-Set candidate windows.")
    parser.add_argument("--top", type=int, default=5)
    # Sorting by score alone surfaces near-empty windows: the lowest-scoring
    # candidates hold 8 notes in 20 seconds at polyphony 0.02. Those are not
    # easy, they are blank, and annotating them teaches nothing. The floor
    # keeps windows with real material; the 25th percentile is 55 notes.
    parser.add_argument("--min-notes", type=int, default=40, help="drop windows with too little material")
    parser.add_argument("--max-notes", type=int, default=120, help="drop windows denser than this")
    args = parser.parse_args(argv)

    if not CANDIDATES.is_file():
        print(f"error: candidate file not found: {CANDIDATES}", file=sys.stderr)
        return 1

    payload = json.loads(CANDIDATES.read_text(encoding="utf-8"))
    rows = payload["rows"]

    # Each row counts the notes of one file, but a segment is annotated as the
    # merged melody+accomp pair, so the row alone understates the real workload
    # by roughly half. Sum with the sibling window where one exists.
    by_window = {(row["stem"], row["start"], row["end"]): row for row in rows}
    for row in rows:
        sibling = sibling_stem(row["stem"])
        partner = by_window.get((sibling, row["start"], row["end"])) if sibling else None
        row["paired_note_count"] = row["note_count"] + (partner["note_count"] if partner else 0)
        row["paired"] = partner is not None

    excluded = hard_set_segment_ids()
    # A whole arrangement is set aside once any of its windows is in the Hard
    # Set: different excerpts of the same transcription share its texture.
    excluded_pieces = {piece_of(segment_id) for segment_id in excluded}
    taken = claimed_windows()

    after_exclusion = [
        row for row in rows
        if row["segment_id"] not in excluded
        and piece_of(row["segment_id"]) not in excluded_pieces
        and (row["midi_path"], row["start"], row["end"]) not in taken
    ]
    kept = [row for row in after_exclusion if args.min_notes <= row["paired_note_count"] <= args.max_notes]

    kept.sort(key=lambda row: (row["score"], row["paired_note_count"]))
    # Both halves of a pair describe the same excerpt; keep one of them.
    seen_windows: set[tuple[str, float, float]] = set()
    chosen = []
    for row in kept:
        key = (min(row["stem"], sibling_stem(row["stem"]) or row["stem"]), row["start"], row["end"])
        if key in seen_windows:
            continue
        seen_windows.add(key)
        chosen.append(row)
        if len(chosen) >= args.top:
            break

    print(f"candidates {len(rows)}")
    print(f"  excluded as Hard Set / already ingested  {len(rows) - len(after_exclusion)}"
          f"  ({len(excluded_pieces)} arrangements, {len(taken) // 2} ingested windows)")
    print(f"  outside {args.min_notes}-{args.max_notes} merged notes         {len(after_exclusion) - len(kept)}")
    print(f"  remaining                               {len(kept)}")
    print(f"\nshowing the {len(chosen)} lowest-difficulty of those\n")
    for index, row in enumerate(chosen, 1):
        paired_note = "" if row["paired"] else "   (no sibling file found; count is one hand only)"
        print(f"{index}. {row['segment_id']}")
        print(f"   曲目     {row['stem']}")
        print(f"   时间     {row['start']:.1f} - {row['end']:.1f} s  ({row['duration']:.1f} s)")
        print(f"   音符     {row['paired_note_count']} (melody+accomp 合并后){paired_note}")
        print(f"   复音度   {row['polyphony']:.2f} (峰值 {row['polyphony_max']:.0f})")
        print(f"   难度分   {row['score']:.3f}   歧义度 {row['ambiguity_likelihood']:.3f}")
        print(f"   理由     {', '.join(row['reasons']) or '(none)'}")
        print()

    print("挑选建议：优先看「音符」和「复音度」两列，它们与难度分的算法无关；")
    print("难度分本身与 B1 使用同一批规则特征，据它排序存在循环性。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
