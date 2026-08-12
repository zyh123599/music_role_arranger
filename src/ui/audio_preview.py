"""Preview audio for a segment, rendered offline and cached outside the repo.

Rendering degrades quietly: when fluidsynth or a SoundFont is missing the
caller gets a reason string to display and annotation continues unaffected.
No network access is ever attempted.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any

from src.media.midi_parser import render_midi_if_possible

ROOT = Path(__file__).resolve().parents[2]

SOUNDFONT_ENV = "MRA_SOUNDFONT"

# Probed in order. The bundled TimGM6mb ships with pretty_midi; FluidR3_GM is
# the usual system install but its public mirrors are currently unreachable.
SOUNDFONT_CANDIDATES = (
    ROOT / "assets/soundfonts/TimGM6mb.sf2",
    Path("/usr/share/sounds/sf2/FluidR3_GM.sf2"),
    Path("/usr/share/soundfonts/FluidR3_GM.sf2"),
    Path("/usr/share/soundfonts/default.sf2"),
    Path("/usr/share/sounds/sf2/default-GM.sf2"),
)


def probe_soundfont() -> Path | None:
    env_value = os.environ.get(SOUNDFONT_ENV)
    if env_value:
        candidate = Path(env_value).expanduser()
        if candidate.is_file():
            return candidate
    for candidate in SOUNDFONT_CANDIDATES:
        if candidate.is_file():
            return candidate
    return None


def dependencies_available() -> bool:
    return shutil.which("fluidsynth") is not None and probe_soundfont() is not None


def cache_dir() -> Path:
    path = Path(tempfile.gettempdir()) / "mra_render_cache"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _digest(midi_path: Path) -> str:
    h = hashlib.sha256()
    with midi_path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def single_track_midi(midi_path: Path, track_index: int) -> Path | None:
    """Write a copy of ``midi_path`` keeping only one note-bearing track.

    Tempo and time-signature metadata live on their own track in these files,
    so every track that carries no notes is kept -- dropping them would play
    the excerpt at the wrong speed.
    """
    import mido

    source = mido.MidiFile(str(midi_path))
    if not 0 <= track_index < len(source.tracks):
        return None

    out = mido.MidiFile(ticks_per_beat=source.ticks_per_beat, type=source.type)
    for index, track in enumerate(source.tracks):
        carries_notes = any(message.type == "note_on" for message in track)
        if carries_notes and index != track_index:
            continue
        out.tracks.append(track)

    target = cache_dir() / f"{midi_path.stem}.{_digest(midi_path)}.track{track_index}.mid"
    out.save(str(target))
    return target


def track_preview_wav(midi_path: str | Path, track_index: int) -> dict[str, Any]:
    """Render one track of ``midi_path`` on its own.

    Hearing a single hand is the most direct way to tell a melody from an
    accompaniment; the mixed preview cannot separate them.
    """
    midi = Path(midi_path)
    if not midi.is_file():
        return {"available": False, "wav_path": None, "reason": "missing_midi"}
    if not dependencies_available():
        return {"available": False, "wav_path": None, "reason": "missing_deps"}
    try:
        filtered = single_track_midi(midi, track_index)
    except Exception as exc:  # pragma: no cover - depends on the MIDI payload
        return {"available": False, "wav_path": None, "reason": f"split_failed: {exc}"}
    if filtered is None:
        return {"available": False, "wav_path": None, "reason": "no_such_track"}
    return preview_wav(filtered)


def preview_wav(midi_path: str | Path) -> dict[str, Any]:
    """Render ``midi_path`` to a cached WAV.

    Returns ``{"available": bool, "wav_path": str | None, "reason": str | None}``
    where ``reason`` is ``"missing_deps"`` or the raw renderer error.
    """
    midi = Path(midi_path)
    if not midi.is_file():
        return {"available": False, "wav_path": None, "reason": "missing_midi"}
    if not dependencies_available():
        return {"available": False, "wav_path": None, "reason": "missing_deps"}

    target = cache_dir() / f"{midi.stem}.{_digest(midi)}.wav"
    if target.is_file() and target.stat().st_size > 0:
        return {"available": True, "wav_path": str(target), "reason": None}

    result = render_midi_if_possible(midi, target, soundfont=str(probe_soundfont()))
    if result.get("rendered"):
        return {"available": True, "wav_path": str(target), "reason": None}
    return {"available": False, "wav_path": None, "reason": result.get("reason")}
