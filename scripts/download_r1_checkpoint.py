#!/usr/bin/env python3
"""Download R1 LeadInstrumentDetection checkpoints with resume/retry."""

from __future__ import annotations

import argparse
import time
from pathlib import Path

from huggingface_hub import hf_hub_download


DEFAULT_REPO = "LongshenOu/lead-inst-track-cls-medleydb"
DEFAULT_FILE = "track_cls_medleydb.ckpt"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-id", default=DEFAULT_REPO)
    parser.add_argument("--filename", default=DEFAULT_FILE)
    parser.add_argument("--out-dir", type=Path, default=Path("checkpoints/r1"))
    parser.add_argument("--cache-dir", type=Path, default=Path("checkpoints/hf_cache"))
    parser.add_argument("--retries", type=int, default=3)
    parser.add_argument("--sleep", type=float, default=10.0)
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    args.cache_dir.mkdir(parents=True, exist_ok=True)

    last_error: Exception | None = None
    for attempt in range(1, args.retries + 1):
        try:
            path = hf_hub_download(
                repo_id=args.repo_id,
                filename=args.filename,
                local_dir=str(args.out_dir),
                cache_dir=str(args.cache_dir),
                local_dir_use_symlinks=False,
                resume_download=True,
            )
            p = Path(path)
            print(f"downloaded={p}")
            print(f"size={p.stat().st_size}")
            return
        except Exception as exc:  # noqa: BLE001 - downloader reports varied network exceptions.
            last_error = exc
            print(f"attempt={attempt} failed: {type(exc).__name__}: {exc}")
            if attempt < args.retries:
                time.sleep(args.sleep)

    raise SystemExit(f"download failed after {args.retries} attempts: {last_error}")


if __name__ == "__main__":
    main()

