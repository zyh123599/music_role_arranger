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
