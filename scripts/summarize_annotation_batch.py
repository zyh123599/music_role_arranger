#!/usr/bin/env python
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from statistics import mean
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.annotation.consistency import check_annotation_consistency
from src.schemas.validation import ValidationError, load_json, validate_role_annotation


def iter_annotation_files(paths: list[str]) -> list[Path]:
    files: list[Path] = []
    for raw in paths:
        path = Path(raw)
        if path.is_dir():
            files.extend(sorted(path.glob("*.json")))
        elif path.exists():
            files.append(path)
    return files


def summarize(paths: list[str]) -> dict[str, Any]:
    files = iter_annotation_files(paths)
    role_counts: Counter[str] = Counter()
    technique_counts: Counter[str] = Counter()
    schema_errors: list[dict[str, str]] = []
    consistency_warnings: list[dict[str, str]] = []
    consistency_errors: list[dict[str, str]] = []
    durations: list[float] = []
    segment_count = 0
    voice_stream_ids: set[str] = set()
    handoff_count = 0
    shared_primary_count = 0
    no_unique_primary_count = 0
    ambiguous_count = 0
    voice_label_count = 0
    confidences: list[float] = []

    for file in files:
        try:
            data = load_json(file)
            validate_role_annotation(data)
        except (OSError, ValueError, ValidationError) as exc:
            schema_errors.append({"file": str(file), "message": str(exc)})
            continue
        durations.append(float(data.get("duration") or 0.0))
        voice_stream_ids.update(v["voice_id"] for v in data.get("voice_streams", []))
        handoff_count += len(data.get("handoffs", []))
        segment_count += len(data.get("segments", []))
        for seg in data.get("segments", []):
            if seg.get("no_unique_primary"):
                no_unique_primary_count += 1
            for voice in seg.get("voices", []):
                voice_label_count += 1
                role_counts[voice["role"]] += 1
                technique_counts.update(voice.get("techniques", []))
                shared_primary_count += int(bool(voice.get("shared_primary")))
                ambiguous_count += int(bool(voice.get("ambiguous")) or voice.get("role") == "AMBIGUOUS_NONE")
                if isinstance(voice.get("role_confidence"), (int, float)):
                    confidences.append(float(voice["role_confidence"]))
        consistency = check_annotation_consistency(data, gold=data.get("annotation", {}).get("status") == "final")
        for item in consistency["warnings"]:
            consistency_warnings.append({"file": str(file), **item})
        for item in consistency["errors"]:
            consistency_errors.append({"file": str(file), **item})

    return {
        "schema_version": "1.0.0",
        "annotation_files": [str(f) for f in files],
        "song_count": len(durations),
        "total_duration": sum(durations),
        "segment_count": segment_count,
        "voice_stream_count": len(voice_stream_ids),
        "role_distribution": dict(role_counts),
        "technique_distribution": dict(technique_counts),
        "handoff_count": handoff_count,
        "shared_primary_count": shared_primary_count,
        "no_unique_primary_count": no_unique_primary_count,
        "ambiguity_ratio": (ambiguous_count / voice_label_count) if voice_label_count else 0.0,
        "average_confidence": mean(confidences) if confidences else None,
        "schema_errors": schema_errors,
        "consistency_errors": consistency_errors,
        "consistency_warnings": consistency_warnings,
    }


def write_markdown(report: dict[str, Any], path: Path) -> None:
    lines = [
        "# First Batch Annotation Report",
        "",
        f"- Songs: {report['song_count']}",
        f"- Total duration: {report['total_duration']:.2f}s",
        f"- Segments: {report['segment_count']}",
        f"- Voice streams: {report['voice_stream_count']}",
        f"- Handoffs: {report['handoff_count']}",
        f"- Shared primary labels: {report['shared_primary_count']}",
        f"- No-unique-primary segments: {report['no_unique_primary_count']}",
        f"- Ambiguity ratio: {report['ambiguity_ratio']:.3f}",
        f"- Average confidence: {report['average_confidence']}",
        f"- Schema errors: {len(report['schema_errors'])}",
        f"- Consistency errors: {len(report['consistency_errors'])}",
        f"- Consistency warnings: {len(report['consistency_warnings'])}",
        "",
        "## Role Distribution",
    ]
    for key, value in sorted(report["role_distribution"].items()):
        lines.append(f"- {key}: {value}")
    lines.append("")
    lines.append("## Technique Distribution")
    for key, value in sorted(report["technique_distribution"].items()):
        lines.append(f"- {key}: {value}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Summarize a Phase 1 annotation batch.")
    parser.add_argument("--annotations", nargs="+", default=["data/hard_set/annotations"])
    parser.add_argument("--out-json", default="outputs/phase1_annotation/first_batch_report.json")
    parser.add_argument("--out-md", default="outputs/phase1_annotation/first_batch_report.md")
    args = parser.parse_args()
    report = summarize(args.annotations)
    out_json = Path(args.out_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    write_markdown(report, Path(args.out_md))
    print(f"Wrote {out_json} and {args.out_md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

