#!/usr/bin/env python3
"""Run R1 frame-level inference with explicit CLI options.

This is a local wrapper around the upstream model/dataset code. It avoids
editing `external/LeadInstrumentDetection/infer.py`, whose split and output
behavior are hardcoded.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import torch


ROOT = Path(__file__).resolve().parents[1]
R1_ROOT = ROOT / "external" / "LeadInstrumentDetection"
if str(R1_ROOT) not in sys.path:
    sys.path.insert(0, str(R1_ROOT))

import mlconfig  # noqa: E402
from r1_offline import patch_mert_from_pretrained  # noqa: E402
from lightning_model import load_lit_model  # noqa: E402
from solo_datasets import get_dataloader  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=str(ROOT / "configs/r1_track_cls_medley.local.yaml"))
    parser.add_argument("--split", default="test", choices=["train", "valid", "test"])
    parser.add_argument("--limit", type=int, default=1, help="Number of batches to run; 0 means all.")
    parser.add_argument("--out", type=Path, default=ROOT / "outputs/r1_reproduction/raw_predictions/predictions.json")
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--channel-classification", action="store_true", default=True)
    args = parser.parse_args()

    config = mlconfig.load(args.config)
    config.dataset.num_workers = 0
    config.dataset.batch_size = 1

    ckpt = Path(config.model.ckpt_fp)
    if not ckpt.exists():
        raise SystemExit(f"Missing checkpoint: {ckpt}")

    device = torch.device(args.device if torch.cuda.is_available() and args.device == "cuda" else "cpu")
    t0 = time.time()
    patch_mert_from_pretrained()
    lit_model = load_lit_model(config)
    model = lit_model.model.to(device)
    model.eval()
    loader = get_dataloader(config, split=args.split, bs=1, num_workers=0)

    results = []
    max_mem_before = torch.cuda.max_memory_allocated() if device.type == "cuda" else 0
    with torch.no_grad():
        for batch_idx, batch in enumerate(loader):
            if args.limit and batch_idx >= args.limit:
                break
            audios = batch["audio"].to(device)
            inst_ids = batch["inst_ids"].to(device)
            labels = batch["label"]
            logits = model(audios, insts=inst_ids)
            if args.channel_classification:
                n_channels = audios.size(1)
                logits[:, :, n_channels + 1 :] = -1e6
            probs = torch.softmax(logits, dim=-1)
            conf, preds = probs.max(dim=-1)

            meta = loader.dataset.meta[batch_idx]
            results.append(
                {
                    "batch_idx": batch_idx,
                    "sample_id": meta.get("id"),
                    "seg_audio_dir": meta.get("seg_audio_dir"),
                    "original_start": meta.get("original_start"),
                    "original_end": meta.get("original_end"),
                    "annotations": meta.get("annotations", []),
                    "inst_ids": inst_ids.cpu().reshape(-1).tolist(),
                    "label": labels.cpu().reshape(-1).tolist(),
                    "pred": preds.cpu().reshape(-1).tolist(),
                    "confidence": conf.cpu().reshape(-1).tolist(),
                    "logit_shape": list(logits.shape),
                    "audio_shape": list(audios.shape),
                }
            )

    elapsed = time.time() - t0
    max_mem_after = torch.cuda.max_memory_allocated() if device.type == "cuda" else 0
    payload = {
        "config": args.config,
        "split": args.split,
        "checkpoint": str(ckpt),
        "device": str(device),
        "elapsed_sec": elapsed,
        "cuda_max_memory_bytes": max_mem_after - max_mem_before,
        "n_results": len(results),
        "results": results,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(args.out)


if __name__ == "__main__":
    main()
