#!/usr/bin/env python
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "data/hard_set/manifests/hard_set_template.json"


def create_manifest(output: Path, overwrite: bool = False) -> Path:
    if output.exists() and not overwrite:
        raise FileExistsError(f"{output} already exists; use --overwrite to replace it")
    output.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(TEMPLATE, output)
    data = json.loads(output.read_text(encoding="utf-8"))
    if len(data.get("cases", [])) != 10:
        raise ValueError("Hard Set template must contain exactly 10 placeholder cases")
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a Phase 1 Hard Set manifest from the template.")
    parser.add_argument("--output", default="data/hard_set/manifests/hard_set.json")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    out = create_manifest(ROOT / args.output, overwrite=args.overwrite)
    print(f"Wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

