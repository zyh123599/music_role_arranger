#!/usr/bin/env python3
"""Convert R1 MedleyDB song-level lead annotations to roles.json.

This is a schema bridge, not a model runner. It converts the annotation format
released by `Sonata165/LeadInstrumentDetection` into this project's dynamic role
path format so UI and downstream decoding can be built before model inference is
fully reproduced.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def timecode_to_seconds(timecode: str) -> float:
    minutes, seconds = timecode.split(":")
    return int(minutes) * 60 + float(seconds)


def parse_stem(stem: str) -> tuple[str, str]:
    """Return stable track id and normalized instrument name from R1 stem."""
    if "#" not in stem:
        return stem, stem
    stem_id, inst = stem.split("#", 1)
    return stem_id, inst


def convert_song(song_id: str, annotations: list[dict]) -> dict:
    tracks_by_id: dict[str, dict] = {}
    segments: list[dict] = []

    for ann in annotations:
        lead = ann["lead_inst"]
        track_id, inst = parse_stem(lead)
        tracks_by_id.setdefault(
            track_id,
            {
                "track_id": track_id,
                "name": lead,
                "instrument": inst,
            },
        )
        start = timecode_to_seconds(ann["lead_start"])
        end = timecode_to_seconds(ann["lead_end"])
        segments.append(
            {
                "start": start,
                "end": end,
                "bar_start": None,
                "bar_end": None,
                "roles": [
                    {
                        "stream_id": f"{track_id}:lead",
                        "track_id": track_id,
                        "role": "PRIMARY_MELODY",
                        "confidence": 1.0,
                        "theme_id": None,
                        "evidence": ["R1_MEDLEYDB_LEAD_ANNOTATION"],
                    }
                ],
            }
        )

    segments.sort(key=lambda x: (x["start"], x["end"]))
    return {
        "schema_version": "0.1",
        "source": "r1_medleydb_song_annotation",
        "song_id": song_id,
        "time_unit": "seconds",
        "tracks": sorted(tracks_by_id.values(), key=lambda x: int(x["track_id"]) if x["track_id"].isdigit() else x["track_id"]),
        "segments": segments,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--metadata-song", required=True, type=Path)
    parser.add_argument("--song-id", required=True)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()

    data = json.loads(args.metadata_song.read_text(encoding="utf-8"))
    if args.song_id not in data:
        known = ", ".join(list(data)[:10])
        raise SystemExit(f"Unknown song_id {args.song_id!r}. First known ids: {known}")

    roles = convert_song(args.song_id, data[args.song_id])
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(roles, ensure_ascii=False, indent=2), encoding="utf-8")
    print(args.out)


if __name__ == "__main__":
    main()

