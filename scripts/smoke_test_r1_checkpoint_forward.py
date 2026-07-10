#!/usr/bin/env python3
"""Run a synthetic multitrack forward pass through the loaded R1 checkpoint."""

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
from inst_utils_cross_dataset import InstTokenizer, from_stem_name_get_inst_name  # noqa: E402
from lightning_model import load_lit_model  # noqa: E402
from r1_offline import patch_mert_from_pretrained  # noqa: E402


def make_sine(freq: float, sr: int, seconds: float, amp: float = 0.2) -> torch.Tensor:
    t = torch.arange(int(sr * seconds), dtype=torch.float32) / sr
    return amp * torch.sin(2 * torch.pi * freq * t)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=str(ROOT / "configs/r1_track_cls_medley.local.yaml"))
    parser.add_argument("--out-report", type=Path, default=ROOT / "outputs/r1_reproduction/metrics/synthetic_forward_report.json")
    parser.add_argument("--out-pred", type=Path, default=ROOT / "outputs/r1_reproduction/raw_predictions/synthetic_prediction.pt")
    parser.add_argument("--device", default="cuda")
    args = parser.parse_args()

    config = mlconfig.load(args.config)
    ckpt = Path(config.model.ckpt_fp)
    if not ckpt.exists():
        raise SystemExit(f"Missing checkpoint: {ckpt}")

    sr = int(config.dataset.tgt_sr)
    seconds = float(config.dataset.segment_length)
    label_frame_rate = int(config.dataset.label_frame_rate)
    expected_frames = int(seconds * label_frame_rate)

    tokenizer = InstTokenizer()
    stem_names = ["0#mix", "1#piano", "2#acoustic_guitar", "3#female_singer"]
    # R1's collate_fn pads each 5s clip by sr / label_frame_rate samples.
    # Without this 320-sample pad at 24 kHz, MERT returns 374 frames instead
    # of the expected 375 labels.
    model_seconds = seconds + 1.0 / label_frame_rate
    stem1 = make_sine(440.0, sr, model_seconds, amp=0.15)
    stem2 = make_sine(660.0, sr, model_seconds, amp=0.12)
    stem3 = torch.zeros_like(stem1)
    mix = torch.clamp(stem1 + stem2 + stem3, -1.0, 1.0)
    audio = torch.stack([mix, stem1, stem2, stem3], dim=0).unsqueeze(0)
    inst_ids = torch.tensor(
        [[tokenizer.convert_inst_to_id(from_stem_name_get_inst_name(s)) for s in stem_names]],
        dtype=torch.long,
    )
    label = torch.zeros((1, expected_frames), dtype=torch.long)

    device = torch.device(args.device if args.device == "cuda" and torch.cuda.is_available() else "cpu")
    patch_mert_from_pretrained()
    lit_model = load_lit_model(config)
    model = lit_model.model.eval().to(device)

    if device.type == "cuda":
        torch.cuda.reset_peak_memory_stats()
    t0 = time.time()
    with torch.no_grad():
        logits = model(audio.to(device), insts=inst_ids.to(device))
        n_channels = audio.shape[1]
        logits[:, :, n_channels + 1 :] = -1e6
        probs = torch.softmax(logits, dim=-1)
        conf, pred = probs.max(dim=-1)
    if device.type == "cuda":
        torch.cuda.synchronize()
    elapsed = time.time() - t0

    finite_logits = torch.isfinite(logits).all().item()
    finite_probs = torch.isfinite(probs).all().item()
    prob_sum_deviation = (probs.sum(dim=-1) - 1).abs().max().item()
    frame_count_ok = logits.shape[1] == expected_frames

    pred_payload = {
        "config": args.config,
        "checkpoint": str(ckpt.resolve()),
        "device": str(device),
        "stem_names": stem_names,
        "sample_rate": sr,
        "segment_length_sec": seconds,
        "model_input_length_sec": model_seconds,
        "label_frame_rate": label_frame_rate,
        "audio_shape": list(audio.shape),
        "inst_ids_shape": list(inst_ids.shape),
        "label_shape": list(label.shape),
        "logits_shape": list(logits.shape),
        "probs_shape": list(probs.shape),
        "pred_shape": list(pred.shape),
        "expected_frames": expected_frames,
        "frame_count_ok": frame_count_ok,
        "finite_logits": finite_logits,
        "finite_probs": finite_probs,
        "prob_sum_max_deviation": prob_sum_deviation,
        "elapsed_sec": elapsed,
        "cuda_peak_memory_bytes": torch.cuda.max_memory_allocated() if device.type == "cuda" else 0,
        "prediction_unique": sorted(set(pred.cpu().reshape(-1).tolist())),
        "mean_confidence": float(conf.mean().cpu()),
        "notes": [
            "Synthetic audio has no musicological meaning.",
            "This only verifies checkpoint/model/input/forward compatibility.",
        ],
    }

    if not finite_logits or not finite_probs:
        raise SystemExit("NaN/Inf detected in synthetic forward")
    if not frame_count_ok:
        raise SystemExit(f"Unexpected frame count: got {logits.shape[1]}, expected {expected_frames}")

    args.out_report.parent.mkdir(parents=True, exist_ok=True)
    args.out_pred.parent.mkdir(parents=True, exist_ok=True)
    args.out_report.write_text(json.dumps(pred_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    torch.save(
        {
            "audio": audio.cpu(),
            "inst_ids": inst_ids.cpu(),
            "label": label.cpu(),
            "logits": logits.cpu(),
            "probs": probs.cpu(),
            "pred": pred.cpu(),
            "confidence": conf.cpu(),
            "report": pred_payload,
        },
        args.out_pred,
    )
    print(args.out_report)
    print(json.dumps(pred_payload, ensure_ascii=False, indent=2)[:4000])
    print(args.out_pred)


if __name__ == "__main__":
    main()
