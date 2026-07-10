#!/usr/bin/env python
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.schemas.validation import load_json, validate_role_annotation


def main() -> int:
    parser = argparse.ArgumentParser(description="Export audio clips for annotation segments using ffmpeg.")
    parser.add_argument("--annotation", required=True)
    parser.add_argument("--output-dir", default="data/hard_set/audio/segments")
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    data = load_json(args.annotation)
    validate_role_annotation(data)
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        print("ERROR: ffmpeg not found; install ffmpeg before extracting audio clips.", file=sys.stderr)
        return 2
    audio = Path(data["audio_path"])
    if not audio.exists():
        print(f"ERROR: audio_path does not exist: {audio}", file=sys.stderr)
        return 2
    out_dir = Path(args.output_dir) / data["song_id"]
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = []
    for segment in data["segments"][: args.limit]:
        start = float(segment["start"])
        duration = float(segment["end"]) - start
        out = out_dir / f"{segment['segment_id']}.wav"
        proc = subprocess.run(
            [ffmpeg, "-y", "-ss", str(start), "-t", str(duration), "-i", str(audio), "-acodec", "pcm_s16le", str(out)],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            print(f"ERROR: ffmpeg failed for {segment['segment_id']}: {proc.stderr[-1000:]}", file=sys.stderr)
            return 2
        manifest.append({"segment_id": segment["segment_id"], "start": start, "end": segment["end"], "path": str(out)})
    manifest_path = out_dir / "segment_clips_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

