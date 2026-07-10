#!/usr/bin/env python3
"""Validate the dedicated LeadInstrumentDetection environment."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import torch


ROOT = Path(__file__).resolve().parents[1]
R1_ROOT = ROOT / "external" / "LeadInstrumentDetection"
if str(R1_ROOT) not in sys.path:
    sys.path.insert(0, str(R1_ROOT))


def show_module(name: str) -> None:
    module = importlib.import_module(name)
    print(f"{name}: {getattr(module, '__version__', 'ok')}")


def main() -> None:
    print(f"python: {sys.version.split()[0]}")
    print(f"torch: {torch.__version__}")
    print(f"cuda_available: {torch.cuda.is_available()}")
    if torch.cuda.is_available():
        print(f"gpu: {torch.cuda.get_device_name(0)}")
        x = torch.randn(2, 3, device="cuda")
        print(f"cuda_tensor_sum: {float((x @ x.t()).sum().cpu()):.6f}")

    for name in [
        "torchaudio",
        "transformers",
        "lightning",
        "pytorch_lightning",
        "librosa",
        "soundfile",
        "mlconfig",
        "sklearn",
    ]:
        show_module(name)

    # R1 core imports.
    import solo_datasets  # noqa: F401
    import lightning_model  # noqa: F401
    import solo_models  # noqa: F401
    from solo_models import MertSoloDetectorChattnChcls  # noqa: F401

    # Minimal R1 module sanity check that does not download MERT weights.
    # The full model initializes MERT via `from_pretrained`, so checkpoint/model
    # loading is tested separately once the MERT cache and R1 checkpoint exist.
    from inst_utils_cross_dataset import InstTokenizer

    tokenizer = InstTokenizer()
    print(f"r1_imports: ok")
    print(f"r1_inst_vocab_size: {tokenizer.vocab_size()}")


if __name__ == "__main__":
    main()

