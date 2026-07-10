#!/usr/bin/env python3
"""Smoke test for R1 annotation to local roles schema conversion."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    metadata = ROOT / "external/LeadInstrumentDetection/datasets/MedleyDB/metadata_song.json"
    out = ROOT / "outputs/examples/AimeeNorwich_Child.roles.json"

    subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/r1_medley_to_roles.py"),
            "--metadata-song",
            str(metadata),
            "--song-id",
            "AimeeNorwich_Child",
            "--out",
            str(out),
        ],
        check=True,
    )

    roles = json.loads(out.read_text(encoding="utf-8"))
    assert roles["song_id"] == "AimeeNorwich_Child"
    assert roles["time_unit"] == "seconds"
    assert len(roles["segments"]) == 4
    assert roles["segments"][0]["roles"][0]["role"] == "PRIMARY_MELODY"
    print("OK", out)


if __name__ == "__main__":
    main()

