from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import mido

from src.media.ingest import sha256_file


class MidiIngestError(RuntimeError):
    pass


@dataclass
class ActiveNote:
    onset: float
    velocity: int
    channel: int | None
    program: int | None


def _tempo_at_tick(tempo_events: list[tuple[int, int]], tick: int) -> int:
    current = 500000
    for event_tick, tempo in tempo_events:
        if event_tick <= tick:
            current = tempo
        else:
            break
    return current


def tick_to_seconds(tick: int, ticks_per_beat: int, tempo_events: list[tuple[int, int]]) -> float:
    if tick <= 0:
        return 0.0
    tempo_events = sorted(tempo_events) or [(0, 500000)]
    total = 0.0
    prev_tick = 0
    current_tempo = tempo_events[0][1] if tempo_events[0][0] == 0 else 500000
    for event_tick, tempo in tempo_events:
        if event_tick <= prev_tick:
            current_tempo = tempo
            continue
        if event_tick >= tick:
            break
        total += mido.tick2second(event_tick - prev_tick, ticks_per_beat, current_tempo)
        prev_tick = event_tick
        current_tempo = tempo
    total += mido.tick2second(tick - prev_tick, ticks_per_beat, _tempo_at_tick(tempo_events, prev_tick))
    return float(total)


def parse_midi(path: str | Path, song_id: str | None = None) -> dict[str, Any]:
    midi_path = Path(path)
    try:
        midi = mido.MidiFile(midi_path)
    except Exception as exc:
        raise MidiIngestError(f"Failed to parse MIDI {midi_path}: {exc}") from exc

    tempo_events: list[tuple[int, int]] = [(0, 500000)]
    time_signatures: list[dict[str, Any]] = []
    track_summaries: list[dict[str, Any]] = []
    note_events: list[dict[str, Any]] = []
    max_tick = 0

    for track_index, track in enumerate(midi.tracks):
        abs_tick = 0
        for msg in track:
            abs_tick += int(msg.time)
            max_tick = max(max_tick, abs_tick)
            if msg.type == "set_tempo":
                tempo_events.append((abs_tick, int(msg.tempo)))
            elif msg.type == "time_signature":
                time_signatures.append({
                    "tick": abs_tick,
                    "numerator": int(msg.numerator),
                    "denominator": int(msg.denominator),
                })

    merged_tempos: dict[int, int] = {}
    for tick, tempo in tempo_events:
        merged_tempos[tick] = tempo
    tempo_events = sorted(merged_tempos.items())

    for track_index, track in enumerate(midi.tracks):
        abs_tick = 0
        track_name = f"track_{track_index}"
        current_program_by_channel: dict[int, int] = {}
        active: dict[tuple[int | None, int], list[ActiveNote]] = {}
        programs: set[int] = set()
        channels: set[int] = set()
        for msg in track:
            abs_tick += int(msg.time)
            if msg.type == "track_name":
                track_name = str(msg.name)
            elif msg.type == "program_change":
                current_program_by_channel[int(msg.channel)] = int(msg.program)
                programs.add(int(msg.program))
                channels.add(int(msg.channel))
            elif msg.type == "note_on" and int(msg.velocity) > 0:
                channel = int(msg.channel)
                channels.add(channel)
                key = (channel, int(msg.note))
                active.setdefault(key, []).append(ActiveNote(
                    onset=tick_to_seconds(abs_tick, midi.ticks_per_beat, tempo_events),
                    velocity=int(msg.velocity),
                    channel=channel,
                    program=current_program_by_channel.get(channel),
                ))
            elif msg.type in {"note_off", "note_on"}:
                channel = int(getattr(msg, "channel", 0))
                key = (channel, int(getattr(msg, "note", 0)))
                stack = active.get(key) or []
                if not stack:
                    continue
                opened = stack.pop(0)
                onset = opened.onset
                end = tick_to_seconds(abs_tick, midi.ticks_per_beat, tempo_events)
                if end <= onset:
                    continue
                program = opened.program
                if program is not None:
                    programs.add(program)
                note_events.append({
                    "track_id": f"track_{track_index}",
                    "track_name": track_name,
                    "voice_id": f"track_{track_index}_ch{channel}",
                    "onset": onset,
                    "duration": end - onset,
                    "pitch": int(getattr(msg, "note", 0)),
                    "velocity": opened.velocity,
                    "channel": channel,
                    "program": program,
                })
        track_summaries.append({
            "track_id": f"track_{track_index}",
            "name": track_name,
            "programs": sorted(programs),
            "channels": sorted(channels),
            "note_count": sum(1 for n in note_events if n["track_id"] == f"track_{track_index}"),
        })

    duration = max((n["onset"] + n["duration"] for n in note_events), default=tick_to_seconds(max_tick, midi.ticks_per_beat, tempo_events))
    tempos = [
        {
            "tick": tick,
            "time": tick_to_seconds(tick, midi.ticks_per_beat, tempo_events),
            "bpm": 60000000.0 / tempo,
            "microseconds_per_beat": tempo,
        }
        for tick, tempo in tempo_events
    ]
    for sig in time_signatures:
        sig["time"] = tick_to_seconds(sig["tick"], midi.ticks_per_beat, tempo_events)
    return {
        "schema_version": "1.0.0",
        "song_id": song_id or midi_path.stem,
        "source_midi": str(midi_path),
        "ticks_per_beat": midi.ticks_per_beat,
        "duration": duration,
        "tempo": tempos[0]["bpm"] if tempos else 120.0,
        "tempos": tempos,
        "time_signature": f"{time_signatures[0]['numerator']}/{time_signatures[0]['denominator']}" if time_signatures else None,
        "time_signatures": time_signatures,
        "tracks": track_summaries,
        "note_events": sorted(note_events, key=lambda n: (n["onset"], n["track_id"], n["pitch"])),
    }


def note_events_to_music_analysis(note_data: dict[str, Any]) -> dict[str, Any]:
    track_notes: dict[str, list[dict[str, Any]]] = {}
    for note in note_data.get("note_events", []):
        track_notes.setdefault(note["track_id"], []).append({
            "onset": note["onset"],
            "duration": note["duration"],
            "pitch": note["pitch"],
            "velocity": note.get("velocity"),
            "voice_id": note.get("voice_id"),
        })
    tracks = []
    track_meta = {t["track_id"]: t for t in note_data.get("tracks", [])}
    for track_id, notes in sorted(track_notes.items()):
        meta = track_meta.get(track_id, {})
        tracks.append({
            "track_id": track_id,
            "name": meta.get("name", track_id),
            "instrument": None,
            "programs": meta.get("programs", []),
            "notes": notes,
        })
    return {
        "schema_version": "1.0.0",
        "song_id": note_data.get("song_id"),
        "audio_path": None,
        "duration": note_data.get("duration", 0.0),
        "tempo": note_data.get("tempo"),
        "time_signature": note_data.get("time_signature"),
        "key": None,
        "sections": [],
        "beats": [],
        "bars": [],
        "chords": [],
        "tracks": tracks,
    }


def render_midi_if_possible(midi_path: Path, wav_path: Path, soundfont: str | None = None) -> dict[str, Any]:
    sf2 = soundfont or None
    if sf2 is None:
        candidates = [
            Path(__file__).resolve().parents[2] / "assets" / "soundfonts" / "TimGM6mb.sf2",
            Path("/usr/share/sounds/sf2/FluidR3_GM.sf2"),
            Path("/usr/share/soundfonts/default.sf2"),
            Path("/usr/share/sounds/sf2/default-GM.sf2"),
        ]
        found = next((p for p in candidates if p.exists()), None)
        sf2 = str(found) if found else None
    fluidsynth = shutil.which("fluidsynth")
    if not fluidsynth or not sf2:
        return {
            "rendered": False,
            "reason": "fluidsynth or SoundFont not available; MIDI ingest succeeded without preview WAV.",
            "wav_path": None,
        }
    wav_path.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run([fluidsynth, "-ni", "-F", str(wav_path), "-r", "44100", sf2, str(midi_path)], capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        return {"rendered": False, "reason": proc.stderr.strip()[-500:], "wav_path": None}
    return {"rendered": True, "reason": None, "wav_path": str(wav_path)}


def ingest_midi(input_path: Path, song_id: str, output_root: Path, source: str | None, license_text: str | None, soundfont: str | None = None) -> dict[str, Any]:
    input_path = input_path.expanduser().resolve()
    if not input_path.exists():
        raise MidiIngestError(f"Input MIDI does not exist: {input_path}")
    if input_path.suffix.lower() not in {".mid", ".midi"}:
        raise MidiIngestError(f"Not a MIDI file: {input_path}")

    raw_dir = output_root / "raw" / song_id
    midi_dir = output_root / "midi" / song_id
    note_dir = output_root / "note_events" / song_id
    audio_dir = output_root / "audio" / song_id
    manifest_dir = output_root / "manifests"
    for directory in [raw_dir, midi_dir, note_dir, audio_dir, manifest_dir]:
        directory.mkdir(parents=True, exist_ok=True)

    raw_copy = raw_dir / input_path.name
    midi_copy = midi_dir / f"{song_id}{input_path.suffix.lower()}"
    if not raw_copy.exists():
        shutil.copy2(input_path, raw_copy)
    if not midi_copy.exists():
        shutil.copy2(input_path, midi_copy)

    note_data = parse_midi(midi_copy, song_id=song_id)
    note_path = note_dir / f"{song_id}.note_events.json"
    analysis_path = note_dir / f"{song_id}.music_analysis.json"
    note_path.write_text(json.dumps(note_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    analysis = note_events_to_music_analysis(note_data)
    analysis_path.write_text(json.dumps(analysis, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    render = render_midi_if_possible(midi_copy, audio_dir / f"{song_id}.preview.wav", soundfont=soundfont)

    manifest = {
        "schema_version": "1.0.0",
        "song_id": song_id,
        "media_type": "midi",
        "source": source,
        "license": license_text,
        "input_path": str(input_path),
        "raw_copy": str(raw_copy),
        "midi_path": str(midi_copy),
        "note_events_path": str(note_path),
        "music_analysis_path": str(analysis_path),
        "preview_audio": render,
        "input_sha256": sha256_file(raw_copy),
        "midi_sha256": sha256_file(midi_copy),
        "duration": note_data["duration"],
        "tempo": note_data["tempo"],
        "time_signature": note_data["time_signature"],
        "track_count": len(note_data["tracks"]),
        "note_count": len(note_data["note_events"]),
    }
    manifest_path = manifest_dir / f"{song_id}.midi_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    manifest["manifest_path"] = str(manifest_path)
    return manifest
