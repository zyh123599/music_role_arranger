"""CLI: compare a Gold annotation against a prediction, note by note.

    PYTHONPATH=src python -m role_model.compare --gold <path> --pred <path>

The two sides may describe roles differently. A prediction carries ``note_ids``
and resolves directly; a human annotation made with the current tool carries
only ``voice_id``, and is expanded to the notes of that voice inside the
segment's time window.

Entries that resolve to no note at all are counted and printed, never dropped.
Silently discarding them would inflate the agreement rate with the very cases
the two sides disagree about most.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from role_model.notes import load_note_events, prepare_notes

PITCH_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")


def pitch_name(pitch: int) -> str:
    return f"{PITCH_NAMES[pitch % 12]}{pitch // 12 - 1}"


def load(path: str | Path) -> dict[str, Any]:
    with Path(path).open("r", encoding="utf-8") as f:
        return json.load(f)


def resolve(annotation: dict[str, Any], notes: list[dict[str, Any]]) -> tuple[dict[str, str], list[str]]:
    """Map every annotated entry onto note ids. Returns (roles, unresolved)."""
    known = {note["note_id"] for note in notes}
    by_voice: dict[str, list[dict[str, Any]]] = {}
    for note in notes:
        by_voice.setdefault(str(note.get("voice_id")), []).append(note)

    roles: dict[str, str] = {}
    unresolved: list[str] = []
    for segment in annotation.get("segments", []):
        start = float(segment.get("start", 0.0))
        end = float(segment.get("end", 0.0))
        for entry in segment.get("voices", []):
            role = entry.get("role")
            targets = [nid for nid in entry.get("note_ids", []) if nid in known]
            missing = [nid for nid in entry.get("note_ids", []) if nid not in known]
            for nid in missing:
                unresolved.append(f"{segment.get('segment_id')}: note id not in note events: {nid}")

            if not entry.get("note_ids"):
                voice_id = str(entry.get("voice_id"))
                targets = [
                    note["note_id"] for note in by_voice.get(voice_id, [])
                    if start <= note["onset"] < end
                ]
                if not targets:
                    unresolved.append(
                        f"{segment.get('segment_id')}: voice '{voice_id}' matched no note in {start}-{end}s"
                    )
            for nid in targets:
                roles[nid] = role
    return roles, unresolved


def per_role_scores(gold: dict[str, str], pred: dict[str, str], shared: list[str]) -> dict[str, dict[str, float]]:
    labels = sorted({gold[nid] for nid in shared} | {pred[nid] for nid in shared})
    out: dict[str, dict[str, float]] = {}
    for label in labels:
        tp = sum(1 for nid in shared if gold[nid] == label and pred[nid] == label)
        fp = sum(1 for nid in shared if gold[nid] != label and pred[nid] == label)
        fn = sum(1 for nid in shared if gold[nid] == label and pred[nid] != label)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        out[label] = {
            "support_gold": float(tp + fn),
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
        }
    return out


def compare(gold: dict[str, Any], pred: dict[str, Any], notes: list[dict[str, Any]]) -> dict[str, Any]:
    by_id = {note["note_id"]: note for note in notes}
    gold_roles, gold_unresolved = resolve(gold, notes)
    pred_roles, pred_unresolved = resolve(pred, notes)

    shared = sorted(set(gold_roles) & set(pred_roles), key=lambda nid: (by_id[nid]["onset"], by_id[nid]["pitch"]))
    agreed = sum(1 for nid in shared if gold_roles[nid] == pred_roles[nid])

    disagreements = [
        {
            "note_id": nid,
            "onset": round(by_id[nid]["onset"], 3),
            "duration": round(by_id[nid]["duration"], 3),
            "pitch": pitch_name(by_id[nid]["pitch"]),
            "gold": gold_roles[nid],
            "pred": pred_roles[nid],
        }
        for nid in shared if gold_roles[nid] != pred_roles[nid]
    ]

    per_role = per_role_scores(gold_roles, pred_roles, shared)
    return {
        "notes_total": len(notes),
        "notes_compared": len(shared),
        "agreement": round(agreed / len(shared), 4) if shared else 0.0,
        "gold_only": sorted(set(gold_roles) - set(pred_roles)),
        "pred_only": sorted(set(pred_roles) - set(gold_roles)),
        "unlabelled_by_both": sorted(set(by_id) - set(gold_roles) - set(pred_roles)),
        "per_role": per_role,
        "macro_f1": round(sum(v["f1"] for v in per_role.values()) / max(len(per_role), 1), 4),
        "disagreements": disagreements,
        "unresolved": {"gold": gold_unresolved, "pred": pred_unresolved},
    }


def render(report: dict[str, Any]) -> str:
    lines = [
        f"notes in segment      {report['notes_total']}",
        f"compared (both sides) {report['notes_compared']}",
        f"note-level agreement  {report['agreement']:.1%}",
        f"macro F1              {report['macro_f1']:.4f}",
        "",
        f"{'role':<18}{'support':>9}{'precision':>11}{'recall':>9}{'f1':>9}",
    ]
    for role, scores in sorted(report["per_role"].items()):
        lines.append(
            f"{role:<18}{scores['support_gold']:>9.0f}{scores['precision']:>11.4f}"
            f"{scores['recall']:>9.4f}{scores['f1']:>9.4f}"
        )

    coverage = [
        ("only Gold labelled", report["gold_only"]),
        ("only prediction labelled", report["pred_only"]),
        ("labelled by neither", report["unlabelled_by_both"]),
    ]
    lines += ["", "coverage"]
    lines += [f"  {label:<26}{len(ids)}" for label, ids in coverage]

    for side in ("gold", "pred"):
        problems = report["unresolved"][side]
        if problems:
            lines += ["", f"UNRESOLVED in {side} ({len(problems)}) -- these were not compared:"]
            lines += [f"  {problem}" for problem in problems]

    lines += ["", f"disagreements ({len(report['disagreements'])})"]
    if report["disagreements"]:
        lines.append(f"  {'onset':>8}{'dur':>7}  {'pitch':<6}{'gold':<18}{'pred':<18}")
        for row in report["disagreements"]:
            lines.append(
                f"  {row['onset']:>8.3f}{row['duration']:>7.3f}  {row['pitch']:<6}"
                f"{row['gold']:<18}{row['pred']:<18}"
            )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare a Gold annotation with a prediction, note by note.")
    parser.add_argument("--gold", required=True, type=Path)
    parser.add_argument("--pred", required=True, type=Path)
    parser.add_argument("--segment", default=None, help="segment id for note events (default: gold's song_id)")
    parser.add_argument("--out", type=Path, default=None, help="also write the report as JSON")
    args = parser.parse_args(argv)

    gold, pred = load(args.gold), load(args.pred)
    segment_id = args.segment or gold.get("song_id")
    try:
        notes = prepare_notes(load_note_events(segment_id))
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    report = compare(gold, pred, notes)
    print(render(report))
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
            f.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
