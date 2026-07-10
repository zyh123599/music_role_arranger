#!/usr/bin/env python3
"""Inspect one R1 preprocessed segment and save a structured report."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
R1_ROOT = ROOT / "external" / "LeadInstrumentDetection"
if str(R1_ROOT) not in sys.path:
    sys.path.insert(0, str(R1_ROOT))

import mlconfig  # noqa: E402
from solo_datasets import get_dataloader  # noqa: E402


def tensor_shape(x):
    return list(x.shape) if hasattr(x, "shape") else None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=str(ROOT / "configs/r1_track_cls_medley.local.yaml"))
    parser.add_argument("--split", default="test", choices=["train", "valid", "test"])
    parser.add_argument("--index", type=int, default=0)
    parser.add_argument("--out", type=Path, default=ROOT / "outputs/r1_reproduction/metrics/sample_inspection.json")
    args = parser.parse_args()

    config = mlconfig.load(args.config)
    config.dataset.num_workers = 0
    config.dataset.batch_size = 1

    loader = get_dataloader(config, args.split, bs=1, num_workers=0)
    dataset = loader.dataset
    if len(dataset) == 0:
        raise SystemExit(f"No samples for split={args.split}")
    if args.index >= len(dataset):
        raise SystemExit(f"index={args.index} out of range; dataset length={len(dataset)}")

    sample_meta = dataset.meta[args.index]
    audio_dir = Path(sample_meta["seg_audio_dir"])
    if not audio_dir.is_absolute():
        audio_dir = Path(config.dataset.data_root) / audio_dir

    report = {
        "config": args.config,
        "split": args.split,
        "index": args.index,
        "dataset_len": len(dataset),
        "sample_id": sample_meta.get("id"),
        "seg_audio_dir": str(audio_dir),
        "audio_files": sorted([p.name for p in audio_dir.iterdir()]) if audio_dir.exists() else [],
        "audio_exists": audio_dir.exists(),
        "annotations": sample_meta.get("annotations", []),
        "original_start": sample_meta.get("original_start"),
        "original_end": sample_meta.get("original_end"),
    }

    if not audio_dir.exists():
        report["status"] = "missing_audio_dir"
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(args.out)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        raise SystemExit(2)

    sample = dataset[args.index]
    batch = dataset.collate_fn([sample])

    report.update(
        {
            "status": "ok",
            "sample_shapes": {
                "audio_stack": tensor_shape(sample.get("audio_stack")),
                "inst_ids": tensor_shape(sample.get("inst_ids")),
                "label": tensor_shape(sample.get("label")),
            },
            "batch_shapes": {
                "audio": tensor_shape(batch.get("audio")),
                "inst_ids": tensor_shape(batch.get("inst_ids")),
                "label": tensor_shape(batch.get("label")),
            },
            "label_unique": sorted(set(batch["label"].reshape(-1).tolist())),
            "inst_ids": batch["inst_ids"].reshape(-1).tolist(),
        }
    )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(args.out)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
