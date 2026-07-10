#!/usr/bin/env python3
"""Instantiate the R1 model, load the checkpoint, and move it to GPU eval mode."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import torch


ROOT = Path(__file__).resolve().parents[1]
R1_ROOT = ROOT / "external" / "LeadInstrumentDetection"
if str(R1_ROOT) not in sys.path:
    sys.path.insert(0, str(R1_ROOT))

import mlconfig  # noqa: E402
from r1_offline import patch_mert_from_pretrained  # noqa: E402
from lightning_model import load_lit_model  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=str(ROOT / "configs/r1_track_cls_medley.local.yaml"))
    parser.add_argument("--out", type=Path, default=ROOT / "outputs/r1_reproduction/metrics/checkpoint_load_report.json")
    parser.add_argument("--device", default="cuda")
    args = parser.parse_args()

    config = mlconfig.load(args.config)
    ckpt = Path(config.model.ckpt_fp)
    if not ckpt.exists():
        raise SystemExit(f"Missing checkpoint: {ckpt}")

    device = torch.device(args.device if args.device == "cuda" and torch.cuda.is_available() else "cpu")
    if device.type == "cuda":
        torch.cuda.reset_peak_memory_stats()
        mem_before = torch.cuda.memory_allocated()
    else:
        mem_before = 0

    # Avoid network access for MERT config/weights; checkpoint contains weights.
    patch_mert_from_pretrained()

    # Uses the repository's Lightning loader, so model class and hparams follow R1.
    lit_model = load_lit_model(config)
    model = lit_model.model
    model.eval()
    model.to(device)

    n_total = sum(p.numel() for p in model.parameters())
    n_trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
    model_config = getattr(lit_model, "model_config", {})
    train_config = getattr(lit_model, "train_config", {})

    if device.type == "cuda":
        mem_after = torch.cuda.memory_allocated()
        mem_peak = torch.cuda.max_memory_allocated()
        gpu_name = torch.cuda.get_device_name(0)
    else:
        mem_after = mem_peak = 0
        gpu_name = None

    report = {
        "config": args.config,
        "checkpoint": str(ckpt.resolve()),
        "load_method": "lightning_model.load_lit_model",
        "loaded": True,
        "lit_model_class": type(lit_model).__name__,
        "model_class": type(model).__name__,
        "device": str(device),
        "gpu_name": gpu_name,
        "model_training_mode": model.training,
        "total_parameters": n_total,
        "trainable_parameters": n_trainable,
        "cuda_memory_allocated_before": mem_before,
        "cuda_memory_allocated_after": mem_after,
        "cuda_memory_peak": mem_peak,
        "model_config": json.loads(json.dumps(model_config, default=str)),
        "train_config": json.loads(json.dumps(train_config, default=str)),
        "missing_keys": [],
        "unexpected_keys": [],
        "notes": [
            "Loaded through Lightning load_from_checkpoint. PyTorch Lightning does not expose missing/unexpected keys on successful strict load.",
            "A strict load would have raised if checkpoint keys were incompatible.",
        ],
    }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(args.out)
    print(json.dumps(report, ensure_ascii=False, indent=2)[:4000])


if __name__ == "__main__":
    main()
