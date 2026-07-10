#!/usr/bin/env python3
"""Compute minimal metrics for R1 frame predictions."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from sklearn.metrics import accuracy_score, classification_report, f1_score


def switch_count(seq: list[int]) -> int:
    return sum(1 for a, b in zip(seq, seq[1:]) if a != b)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    payload = json.loads(args.predictions.read_text(encoding="utf-8"))
    y_true, y_pred = [], []
    pred_switches = []
    gt_switches = []
    for item in payload["results"]:
        label = item["label"]
        pred = item["pred"]
        y_true.extend(label)
        y_pred.extend(pred)
        gt_switches.append(switch_count(label))
        pred_switches.append(switch_count(pred))

    metrics = {
        "n_frames": len(y_true),
        "frame_accuracy": accuracy_score(y_true, y_pred) if y_true else None,
        "macro_f1": f1_score(y_true, y_pred, average="macro", zero_division=0) if y_true else None,
        "weighted_f1": f1_score(y_true, y_pred, average="weighted", zero_division=0) if y_true else None,
        "gt_switch_count": sum(gt_switches),
        "pred_switch_count": sum(pred_switches),
        "gt_switch_frequency_per_segment": sum(gt_switches) / max(len(gt_switches), 1),
        "pred_switch_frequency_per_segment": sum(pred_switches) / max(len(pred_switches), 1),
        "classification_report": classification_report(y_true, y_pred, zero_division=0, output_dict=True) if y_true else {},
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    print(args.out)


if __name__ == "__main__":
    main()

