#!/usr/bin/env python3
"""Visualize GT and R1 prediction role timelines."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt


def load_roles(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def collect_tracks(*roles_payloads: dict) -> list[str]:
    names = set()
    for payload in roles_payloads:
        for track in payload.get("tracks", []):
            names.add(track["track_id"])
        for seg in payload.get("segments", []):
            for role in seg.get("roles", []):
                names.add(role["track_id"])
    return sorted(names)


def draw(ax, payload: dict, tracks: list[str], y_offset: float, color: str, label: str) -> None:
    y_lookup = {track: i for i, track in enumerate(tracks)}
    first = True
    for seg in payload.get("segments", []):
        for role in seg.get("roles", []):
            if role["role"] not in {"PRIMARY_MELODY", "AMBIGUOUS_NONE"}:
                continue
            y = y_lookup.get(role["track_id"], 0) + y_offset
            ax.broken_barh(
                [(seg["start"], seg["end"] - seg["start"])],
                (y - 0.16, 0.28),
                facecolors=color,
                alpha=0.75,
                label=label if first else None,
            )
            first = False


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ground-truth", type=Path, required=True)
    parser.add_argument("--prediction", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    gt = load_roles(args.ground_truth)
    pred = load_roles(args.prediction)
    tracks = collect_tracks(gt, pred)

    fig_h = max(4, 0.45 * len(tracks) + 1.5)
    fig, ax = plt.subplots(figsize=(14, fig_h))
    draw(ax, gt, tracks, y_offset=0.12, color="#2E86AB", label="ground truth")
    draw(ax, pred, tracks, y_offset=-0.12, color="#E07B54", label="R1 prediction")
    ax.set_yticks(range(len(tracks)))
    ax.set_yticklabels(tracks)
    ax.set_xlabel("Time (seconds)")
    ax.set_ylabel("Track / Channel")
    ax.set_title(f"R1 Lead Timeline: {gt.get('song_id', pred.get('song_id', 'unknown'))}")
    ax.grid(axis="x", alpha=0.25)
    ax.legend(loc="upper right")
    fig.tight_layout()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.out, dpi=160)
    print(args.out)


if __name__ == "__main__":
    main()

