#!/usr/bin/env python3
"""Inspect the downloaded R1 PyTorch Lightning checkpoint."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import torch


def sha256_file(path: Path, chunk_size: int = 1024 * 1024 * 16) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def tensor_numel(value) -> int:
    return int(value.numel()) if torch.is_tensor(value) else 0


def summarize_hparams(hparams) -> dict:
    if hparams is None:
        return {}
    if isinstance(hparams, dict):
        out = {}
        for key, value in hparams.items():
            if isinstance(value, (str, int, float, bool)) or value is None:
                out[key] = value
            elif isinstance(value, dict):
                out[key] = summarize_hparams(value)
            else:
                out[key] = str(type(value).__name__)
        return out
    return {"_type": type(hparams).__name__, "repr": repr(hparams)[:1000]}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", type=Path, default=Path("checkpoints/r1/track_cls_medleydb.ckpt"))
    parser.add_argument("--out", type=Path, default=Path("outputs/r1_reproduction/metrics/checkpoint_inspection.json"))
    parser.add_argument("--min-size-mb", type=float, default=100.0)
    args = parser.parse_args()

    ckpt = args.checkpoint
    if not ckpt.exists():
        raise SystemExit(f"checkpoint not found: {ckpt}")
    size = ckpt.stat().st_size
    if size < args.min_size_mb * 1024 * 1024:
        raise SystemExit(f"checkpoint too small: {size} bytes")

    sha = sha256_file(ckpt)
    obj = torch.load(ckpt, map_location="cpu")
    if not isinstance(obj, dict):
        raise SystemExit(f"unexpected checkpoint object: {type(obj)}")

    state_dict = obj.get("state_dict")
    if not isinstance(state_dict, dict):
        raise SystemExit("checkpoint missing dict state_dict")

    tensor_count = sum(1 for v in state_dict.values() if torch.is_tensor(v))
    param_count = sum(tensor_numel(v) for v in state_dict.values())
    sample_keys = list(state_dict.keys())[:30]

    report = {
        "checkpoint": str(ckpt.resolve()),
        "exists": True,
        "size_bytes": size,
        "size_mb": round(size / 1024 / 1024, 3),
        "sha256": sha,
        "is_torch_checkpoint": True,
        "top_level_keys": sorted(list(obj.keys())),
        "state_dict_tensor_count": tensor_count,
        "state_dict_numel": param_count,
        "state_dict_sample_keys": sample_keys,
        "hyper_parameters": summarize_hparams(obj.get("hyper_parameters")),
        "epoch": obj.get("epoch"),
        "global_step": obj.get("global_step"),
        "pytorch_lightning_version": obj.get("pytorch-lightning_version"),
        "loops_present": "loops" in obj,
        "callbacks_present": "callbacks" in obj,
        "optimizer_states_present": "optimizer_states" in obj,
        "lr_schedulers_present": "lr_schedulers" in obj,
    }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(args.out)
    print(json.dumps(report, ensure_ascii=False, indent=2)[:4000])


if __name__ == "__main__":
    main()

