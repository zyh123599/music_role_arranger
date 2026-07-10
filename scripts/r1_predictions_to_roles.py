#!/usr/bin/env python3
"""Convert R1 frame-level predictions to local roles.json."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path


def timecode_to_seconds(timecode: str) -> float:
    minutes, seconds = timecode.split(":")
    return int(minutes) * 60 + float(seconds)


def parse_track(stem: str) -> tuple[str, str]:
    if "#" not in stem:
        return stem, stem
    track_id, inst = stem.split("#", 1)
    return track_id, inst


def compress_frames(values: list[int], confs: list[float], frame_rate: int, offset: float):
    if not values:
        return []
    segments = []
    start_idx = 0
    cur = values[0]
    for i, val in enumerate(values[1:], start=1):
        if val != cur:
            c = confs[start_idx:i]
            segments.append((offset + start_idx / frame_rate, offset + i / frame_rate, cur, sum(c) / max(len(c), 1)))
            start_idx = i
            cur = val
    c = confs[start_idx:]
    segments.append((offset + start_idx / frame_rate, offset + len(values) / frame_rate, cur, sum(c) / max(len(c), 1)))
    return segments


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--metadata", type=Path, required=True, help="R1 segmented metadata.json")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--song-id", default=None)
    parser.add_argument("--frame-rate", type=int, default=75)
    args = parser.parse_args()

    pred_payload = json.loads(args.predictions.read_text(encoding="utf-8"))
    metadata = json.loads(args.metadata.read_text(encoding="utf-8"))

    tracks: dict[str, dict] = {}
    out_segments = []
    for item in pred_payload["results"]:
        sample_id = item["sample_id"]
        meta = metadata[sample_id]
        song_id = sample_id.rsplit("-", 1)[0]
        if args.song_id and song_id != args.song_id:
            continue

        audio_dir = Path(meta["seg_audio_dir"])
        # Track names are unavailable in raw prediction JSON if audio is not listed.
        # Use annotation stems for known GT tracks and channel ids for prediction.
        for ann in meta.get("annotations", []):
            tid, inst = parse_track(ann["lead"])
            tracks.setdefault(tid, {"track_id": tid, "name": ann["lead"], "instrument": inst})

        offset = timecode_to_seconds(meta["original_start"])
        for start, end, pred_id, confidence in compress_frames(
            item["pred"], item["confidence"], args.frame_rate, offset
        ):
            if pred_id == 0:
                role = "AMBIGUOUS_NONE"
                track_id = "na"
                name = "na"
                inst = "na"
            else:
                # Channel-class labels are 1-based channel indexes. Without
                # audio filenames in the prediction payload, preserve that
                # channel id as a stable placeholder.
                track_id = f"ch{pred_id}"
                name = track_id
                inst = track_id
                role = "PRIMARY_MELODY"
            tracks.setdefault(track_id, {"track_id": track_id, "name": name, "instrument": inst})
            out_segments.append(
                {
                    "start": round(start, 6),
                    "end": round(end, 6),
                    "bar_start": None,
                    "bar_end": None,
                    "roles": [
                        {
                            "stream_id": f"{track_id}:r1_pred",
                            "track_id": track_id,
                            "role": role,
                            "confidence": round(float(confidence), 6),
                            "theme_id": None,
                            "evidence": ["R1_FRAME_PREDICTION"],
                        }
                    ],
                }
            )

    song_ids = Counter([r["sample_id"].rsplit("-", 1)[0] for r in pred_payload["results"]])
    payload = {
        "schema_version": "0.1",
        "source": "R1_prediction",
        "song_id": args.song_id or (song_ids.most_common(1)[0][0] if song_ids else "unknown"),
        "time_unit": "seconds",
        "tracks": sorted(tracks.values(), key=lambda x: x["track_id"]),
        "segments": sorted(out_segments, key=lambda x: (x["start"], x["end"])),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(args.out)


if __name__ == "__main__":
    main()

