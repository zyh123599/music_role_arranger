from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SUPPORTED_EXTENSIONS = {".mp3", ".wav", ".flac", ".mp4", ".mkv", ".mid", ".midi"}
AUDIO_EXTENSIONS = {".wav", ".flac", ".mp3"}
VIDEO_EXTENSIONS = {".mp4", ".mkv"}


class IngestError(RuntimeError):
    pass


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def require_tool(name: str) -> str:
    found = shutil.which(name)
    if not found:
        raise IngestError(f"Required command '{name}' was not found. Install ffmpeg/ffprobe before ingesting encoded media.")
    return found


def probe_media(path: Path) -> dict[str, Any]:
    require_tool("ffprobe")
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration:stream=codec_type,sample_rate,channels",
        "-of",
        "json",
        str(path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise IngestError(f"ffprobe failed for {path}: {proc.stderr.strip()}")
    raw = json.loads(proc.stdout)
    audio_stream = next((s for s in raw.get("streams", []) if s.get("codec_type") == "audio"), {})
    return {
        "duration": float(raw.get("format", {}).get("duration") or 0.0),
        "sample_rate": int(audio_stream.get("sample_rate") or 0),
        "channels": int(audio_stream.get("channels") or 0),
    }


def run_ffmpeg(input_path: Path, output_path: Path, args: list[str]) -> None:
    require_tool("ffmpeg")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-y", "-i", str(input_path), *args, str(output_path)]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise IngestError(f"ffmpeg failed for {input_path}: {proc.stderr.strip()[-1000:]}")


def ingest_media(
    input_path: Path,
    song_id: str,
    output_root: Path,
    source: str | None = None,
    license_text: str | None = None,
    model_sample_rate: int = 24000,
) -> dict[str, Any]:
    input_path = input_path.expanduser().resolve()
    if not input_path.exists():
        raise IngestError(f"Input file does not exist: {input_path}")
    ext = input_path.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise IngestError(f"Unsupported media extension '{ext}'. Supported: {sorted(SUPPORTED_EXTENSIONS)}")
    if ext in {".mid", ".midi"}:
        from src.media.midi_parser import MidiIngestError, ingest_midi

        try:
            return ingest_midi(input_path, song_id, output_root, source=source, license_text=license_text)
        except MidiIngestError as exc:
            raise IngestError(str(exc)) from exc

    raw_dir = output_root / "raw" / song_id
    audio_dir = output_root / "audio" / song_id
    manifest_dir = output_root / "manifests"
    raw_dir.mkdir(parents=True, exist_ok=True)
    audio_dir.mkdir(parents=True, exist_ok=True)
    manifest_dir.mkdir(parents=True, exist_ok=True)

    raw_copy = raw_dir / input_path.name
    if not raw_copy.exists():
        shutil.copy2(input_path, raw_copy)

    master_wav = audio_dir / f"{song_id}.master.wav"
    model_wav = audio_dir / f"{song_id}.model_mono_{model_sample_rate}.wav"

    if ext == ".wav":
        if not master_wav.exists():
            shutil.copy2(raw_copy, master_wav)
    else:
        run_ffmpeg(raw_copy, master_wav, ["-vn", "-acodec", "pcm_s24le"])

    run_ffmpeg(master_wav, model_wav, ["-vn", "-ac", "1", "-ar", str(model_sample_rate), "-acodec", "pcm_s16le"])

    info = probe_media(master_wav)
    manifest = {
        "schema_version": "1.0.0",
        "song_id": song_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source": source,
        "license": license_text,
        "input_path": str(input_path),
        "raw_copy": str(raw_copy),
        "master_wav": str(master_wav),
        "model_wav": str(model_wav),
        "input_sha256": sha256_file(raw_copy),
        "master_sha256": sha256_file(master_wav),
        "model_sha256": sha256_file(model_wav),
        "duration": info["duration"],
        "sample_rate": info["sample_rate"],
        "channels": info["channels"],
        "synthetic": False,
    }
    manifest_path = manifest_dir / f"{song_id}.media_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    manifest["manifest_path"] = str(manifest_path)
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ingest local MP3/WAV/FLAC/MP4/MKV media into the Hard Set layout.")
    parser.add_argument("--input", required=True, help="Local media file. No network download is performed.")
    parser.add_argument("--song-id", required=True)
    parser.add_argument("--output-root", default="data/hard_set")
    parser.add_argument("--source", default=None)
    parser.add_argument("--license", default=None)
    parser.add_argument("--model-sample-rate", type=int, default=24000)
    args = parser.parse_args(argv)

    try:
        manifest = ingest_media(
            Path(args.input),
            args.song_id,
            Path(args.output_root),
            source=args.source,
            license_text=args.license,
            model_sample_rate=args.model_sample_rate,
        )
    except IngestError as exc:
        print(f"ERROR: {exc}")
        return 2
    print(json.dumps(manifest, indent=2, ensure_ascii=False))
    return 0
