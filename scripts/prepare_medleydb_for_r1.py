#!/usr/bin/env python3
"""Prepare MedleyDB audio into R1's 5s segmented multitrack format."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

import torch
import torchaudio
import yaml


ROOT = Path(__file__).resolve().parents[1]
R1_ROOT = ROOT / "external" / "LeadInstrumentDetection"
if str(R1_ROOT) not in sys.path:
    sys.path.insert(0, str(R1_ROOT))

from utils import timecode_to_seconds  # noqa: E402


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(data, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def find_song_dir(root: Path, song_id: str) -> Path | None:
    candidates = [
        root / song_id,
        root / "Audio" / song_id,
        root / "V1" / song_id,
        root / "v1" / song_id,
    ]
    for c in candidates:
        if c.exists():
            return c
    matches = list(root.rglob(song_id))
    for m in matches:
        if m.is_dir():
            return m
    return None


def find_mix(song_dir: Path, song_id: str) -> Path | None:
    names = [f"{song_id}_MIX.wav", f"{song_id}_MIX.mp3", "mix.wav", "mix.mp3"]
    for name in names:
        p = song_dir / name
        if p.exists():
            return p
    matches = list(song_dir.glob("*_MIX.wav")) + list(song_dir.glob("*_MIX.mp3"))
    return matches[0] if matches else None


def find_metadata(song_dir: Path, song_id: str) -> Path | None:
    names = [f"{song_id}_METADATA.yaml", f"{song_id}_METADATA.yml", "metadata.yaml", "metadata.yml"]
    for name in names:
        p = song_dir / name
        if p.exists():
            return p
    matches = list(song_dir.glob("*_METADATA.yaml")) + list(song_dir.glob("*_METADATA.yml"))
    return matches[0] if matches else None


def stem_entries(song_dir: Path, song_id: str, metadata_path: Path | None) -> list[tuple[str, str, Path]]:
    entries: list[tuple[str, str, Path]] = []
    if metadata_path:
        meta = yaml.safe_load(metadata_path.read_text())
        stems = meta.get("stems", {}) if isinstance(meta, dict) else {}
        stems_dir = song_dir / f"{song_id}_STEMS"
        for stem_name, stem_info in stems.items():
            try:
                stem_id = int(stem_name[1:])
            except Exception:
                continue
            inst = str(stem_info.get("instrument", "unknown")).replace("/", "_").replace(" ", "_")
            fn = stem_info.get("filename")
            if not fn:
                continue
            p = stems_dir / fn
            if not p.exists() and p.suffix.lower() == ".wav":
                alt = p.with_suffix(".mp3")
                if alt.exists():
                    p = alt
            if p.exists():
                entries.append((f"{stem_id}#{inst}", inst, p))
    if not entries:
        stems_dirs = [song_dir / f"{song_id}_STEMS", song_dir / "STEMS", song_dir]
        for stems_dir in stems_dirs:
            if not stems_dir.exists():
                continue
            for p in sorted(list(stems_dir.glob("*.wav")) + list(stems_dir.glob("*.mp3"))):
                if "MIX" in p.name.upper():
                    continue
                entries.append((p.stem, "unknown", p))
            if entries:
                break
    return sorted(entries, key=lambda x: int(x[0].split("#", 1)[0]) if x[0].split("#", 1)[0].isdigit() else x[0])


def load_mono_resampled(path: Path, target_sr: int) -> torch.Tensor:
    wav, sr = torchaudio.load(str(path))
    if wav.dim() == 2 and wav.shape[0] > 1:
        wav = wav.mean(dim=0, keepdim=True)
    if sr != target_sr:
        wav = torchaudio.transforms.Resample(sr, target_sr)(wav)
    peak = wav.abs().max()
    if peak > 0:
        wav = wav / peak * 0.99
    return wav


def save_segment(wav: torch.Tensor, sr: int, start_sec: float, end_sec: float, path: Path) -> None:
    start = int(round(start_sec * sr))
    end = int(round(end_sec * sr))
    seg = wav[:, start:end]
    expected = int(round((end_sec - start_sec) * sr))
    if seg.shape[1] < expected:
        seg = torch.nn.functional.pad(seg, (0, expected - seg.shape[1]))
    path.parent.mkdir(parents=True, exist_ok=True)
    torchaudio.save(str(path), seg[:, :expected], sr)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--medleydb-root", type=Path, required=True)
    parser.add_argument("--r1-metadata", type=Path, default=ROOT / "external/LeadInstrumentDetection/datasets/MedleyDB/v1_segmented/metadata_splitted.json")
    parser.add_argument("--output-root", type=Path, default=ROOT / "data/r1_medleydb/v1_segmented")
    parser.add_argument("--limit-songs", type=int, default=0)
    parser.add_argument("--song-id", default=None)
    parser.add_argument("--target-sr", type=int, default=48000)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--report", type=Path, default=ROOT / "outputs/r1_reproduction/metrics/prepare_medleydb_report.json")
    args = parser.parse_args()

    if not args.medleydb_root.exists():
        raise SystemExit(f"MedleyDB root does not exist: {args.medleydb_root}")
    meta = load_json(args.r1_metadata)
    song_ids = list(meta.keys())
    if args.song_id:
        song_ids = [s for s in song_ids if s == args.song_id]
        if not song_ids:
            raise SystemExit(f"song_id not in R1 metadata: {args.song_id}")
    if args.limit_songs:
        song_ids = song_ids[: args.limit_songs]

    report = {
        "medleydb_root": str(args.medleydb_root),
        "r1_metadata": str(args.r1_metadata),
        "output_root": str(args.output_root),
        "target_sr": args.target_sr,
        "songs": [],
    }
    flat_metadata = {}

    for song_id in song_ids:
        song_report = {"song_id": song_id, "status": "pending"}
        song_dir = find_song_dir(args.medleydb_root, song_id)
        if not song_dir:
            song_report.update({"status": "missing_song_dir"})
            report["songs"].append(song_report)
            continue
        mix_path = find_mix(song_dir, song_id)
        metadata_path = find_metadata(song_dir, song_id)
        stems = stem_entries(song_dir, song_id, metadata_path)
        if not mix_path:
            song_report.update({"status": "missing_mix", "song_dir": str(song_dir)})
            report["songs"].append(song_report)
            continue
        if not stems:
            song_report.update({"status": "missing_stems", "song_dir": str(song_dir), "mix": str(mix_path)})
            report["songs"].append(song_report)
            continue

        mix = load_mono_resampled(mix_path, args.target_sr)
        stem_audio = [(name, load_mono_resampled(path, args.target_sr), path) for name, _inst, path in stems]
        processed = skipped = 0
        for idx, seg in enumerate(meta[song_id]):
            seg_dir = args.output_root / "data" / song_id / str(idx)
            expected_mix = seg_dir / "0#mix.mp3"
            if expected_mix.exists() and not args.overwrite:
                skipped += 1
            else:
                start = timecode_to_seconds(seg["segment_start"])
                end = timecode_to_seconds(seg["segment_end"])
                if end - start < 5.0:
                    song_report.setdefault("warnings", []).append(f"short segment {idx}: {end-start}")
                    continue
                save_segment(mix, args.target_sr, start, end, expected_mix)
                for stem_name, wav, _path in stem_audio:
                    save_segment(wav, args.target_sr, start, end, seg_dir / f"{stem_name}.mp3")
                processed += 1

            annotations = []
            ori_start = seg["segment_start"]
            ori_start_sec = timecode_to_seconds(ori_start)
            ori_end = seg["segment_end"]
            ori_end_sec = timecode_to_seconds(ori_end)
            for ann in seg.get("annotations", []):
                a_start = max(timecode_to_seconds(ann["lead_start"]), ori_start_sec) - ori_start_sec
                a_end = min(timecode_to_seconds(ann["lead_end"]), ori_end_sec) - ori_start_sec
                annotations.append({
                    "start": f"00:{a_start:06.3f}",
                    "end": f"00:{a_end:06.3f}",
                    "lead": ann["lead_inst"],
                })
            flat_metadata[f"{song_id}-{idx}"] = {
                "seg_audio_dir": f"data/{song_id}/{idx}",
                "annotations": annotations,
                "original_start": ori_start,
                "original_end": ori_end,
                "split": seg.get("split", "unknown"),
            }

        song_report.update(
            {
                "status": "ok",
                "song_dir": str(song_dir),
                "mix": str(mix_path),
                "metadata": str(metadata_path) if metadata_path else None,
                "n_stems": len(stems),
                "processed_segments": processed,
                "skipped_existing_segments": skipped,
            }
        )
        report["songs"].append(song_report)

    if flat_metadata:
        save_json(flat_metadata, args.output_root / "metadata.json")
    save_json(report, args.report)
    print(args.report)
    print(json.dumps(report, ensure_ascii=False, indent=2)[:4000])


if __name__ == "__main__":
    main()

