#!/usr/bin/env python
"""Generate the read-only example segment used by the annotation quick start.

data/examples/synthetic_role_annotation.json already describes an 8-second,
96 BPM piece with a lyrical upper voice and an arpeggiated lower voice that
briefly crosses above the melody. That annotation's audio_path pointed at a
file that never existed. This script produces the MIDI and WAV that match it,
so the example is self-consistent and playable offline.

The content is synthetic: it is a UI fixture, not musical evidence.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pretty_midi

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.media.midi_parser import render_midi_if_possible

TEMPO = 96.0
DURATION = 8.0

# Lyrical upper voice: stepwise, long values. Annotated PRIMARY_MELODY.
MELODY = [
    (0.000, 1.250, 72),
    (1.250, 0.625, 74),
    (1.875, 0.625, 76),
    (2.500, 1.250, 74),
    (3.750, 0.625, 72),
    (4.375, 0.625, 71),
    (5.000, 1.500, 72),
    (6.500, 1.500, 69),
]

ARPEGGIO_PITCHES = [48, 52, 55, 60]
EIGHTH = 60.0 / TEMPO / 2.0  # 0.3125 s

# A scale run that climbs above the melody and drops back: this is what makes
# temporary_register_crossing true in the reference annotation.
CROSSING_START = 4.0
CROSSING_END = 4.75
CROSSING_RUN = [72, 74, 76, 77, 79]


def build_accompaniment() -> list[tuple[float, float, int]]:
    notes: list[tuple[float, float, int]] = []
    step = 0
    t = 0.0
    while t < DURATION - 1e-9:
        if CROSSING_START <= t < CROSSING_END:
            t += EIGHTH
            step += 1
            continue
        dur = min(EIGHTH * 0.9, DURATION - t)
        notes.append((t, dur, ARPEGGIO_PITCHES[step % len(ARPEGGIO_PITCHES)]))
        t += EIGHTH
        step += 1

    run_step = (CROSSING_END - CROSSING_START) / len(CROSSING_RUN)
    for i, pitch in enumerate(CROSSING_RUN):
        start = CROSSING_START + i * run_step
        notes.append((start, run_step * 0.9, pitch))
    notes.sort(key=lambda n: (n[0], n[2]))
    return notes


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--midi-out", default="data/examples/synthetic_example.mid")
    parser.add_argument("--wav-out", default="data/examples/synthetic_example.wav")
    parser.add_argument("--sample-rate", default="22050")
    args = parser.parse_args()

    pm = pretty_midi.PrettyMIDI(initial_tempo=TEMPO)
    upper = pretty_midi.Instrument(program=0, name="piano_upper_1")
    lower = pretty_midi.Instrument(program=0, name="piano_lower_1")
    for start, dur, pitch in MELODY:
        upper.notes.append(pretty_midi.Note(velocity=84, pitch=pitch, start=start, end=start + dur))
    for start, dur, pitch in build_accompaniment():
        lower.notes.append(pretty_midi.Note(velocity=58, pitch=pitch, start=start, end=start + dur))
    pm.instruments.extend([upper, lower])

    midi_path = ROOT / args.midi_out
    midi_path.parent.mkdir(parents=True, exist_ok=True)
    pm.write(str(midi_path))
    print(f"MIDI: {midi_path} ({len(upper.notes)} melody + {len(lower.notes)} accomp notes)")

    wav_path = ROOT / args.wav_out
    render = render_midi_if_possible(midi_path, wav_path)
    if not render["rendered"]:
        print(f"WAV : not rendered ({render['reason']})", file=sys.stderr)
        return 1

    # fluidsynth always writes 44.1 kHz stereo and lets the reverb tail run past
    # the last note. Trim to the annotated duration and shrink to mono 22.05 kHz
    # so the fixture stays small enough to track in git.
    trim_to_fixture(wav_path, int(args.sample_rate))
    print(f"WAV : {wav_path}")
    return 0


def trim_to_fixture(wav_path: Path, target_sr: int) -> None:
    import librosa
    import soundfile as sf

    audio, sr = sf.read(wav_path, always_2d=True)
    mono = audio.mean(axis=1)
    mono = mono[: int(DURATION * sr)]
    if target_sr != sr:
        mono = librosa.resample(mono, orig_sr=sr, target_sr=target_sr)
    sf.write(wav_path, mono, target_sr, subtype="PCM_16")


if __name__ == "__main__":
    raise SystemExit(main())
