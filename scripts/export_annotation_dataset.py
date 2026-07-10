#!/usr/bin/env python
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.schemas.validation import validate_role_annotation


def load_annotations(paths: list[str]) -> list[dict[str, Any]]:
    out = []
    for raw_path in paths:
        path = Path(raw_path)
        if path.is_dir():
            files = sorted(path.glob("*.json"))
        else:
            files = [path]
        for file in files:
            data = json.loads(file.read_text(encoding="utf-8"))
            validate_role_annotation(data)
            out.append(data)
    return out


def export_dataset(kind: str, annotations: list[dict[str, Any]], output_root: Path, overwrite: bool = False) -> Path:
    if kind not in {"gold", "gpt_assisted", "silver"}:
        raise ValueError("kind must be one of: gold, gpt_assisted, silver")
    out_dir = output_root / kind
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "dataset.jsonl"
    if out_path.exists() and not overwrite:
        raise FileExistsError(f"{out_path} exists; use --overwrite")

    rows: list[dict[str, Any]] = []
    for ann in annotations:
        status = ann.get("annotation", {}).get("status")
        if kind == "gold" and status != "final":
            continue
        row = {
            "export_kind": kind,
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "song_id": ann["song_id"],
            "schema_version": ann["schema_version"],
            "annotation": ann,
        }
        if kind == "gold":
            row["policy"] = "human_final_labels_only"
        elif kind == "gpt_assisted":
            row["policy"] = "retain_gpt_raw_suggestions_and_human_diffs"
            row["gpt_metadata"] = ann.get("gpt_metadata", {})
        else:
            row["policy"] = "silver_pseudolabels_keep_separate_from_gold"
            row["silver_metadata"] = ann.get("silver_metadata", {})
        rows.append(row)

    with out_path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    meta = {
        "kind": kind,
        "count": len(rows),
        "source_annotation_count": len(annotations),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "separation_policy": "gold, gpt_assisted, and silver are stored in separate directories and never overwrite each other."
    }
    (out_dir / "metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Export annotations as gold, gpt_assisted, or silver datasets.")
    parser.add_argument("--kind", required=True, choices=["gold", "gpt_assisted", "silver"])
    parser.add_argument("--annotations", nargs="+", required=True, help="Annotation files or directories")
    parser.add_argument("--output-root", default="data/hard_set/exports")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    try:
        out = export_dataset(args.kind, load_annotations(args.annotations), Path(args.output_root), overwrite=args.overwrite)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(f"Wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

