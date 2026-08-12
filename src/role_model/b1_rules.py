"""B1: hand-weighted scoring over the existing rule features.

THE WEIGHTS BELOW ARE UNVALIDATED PRIORS. Nothing was fitted; every number is
a guess written from musical reasoning, and no Gold annotation exists yet to
check any of them against. Expect B1 to be wrong in ways this file cannot
anticipate -- ``role_model.compare`` is the instrument for finding out where.

Two project decisions are encoded here rather than left to the weights:

- Being the top voice is deliberately weak evidence for PRIMARY_MELODY. The
  annotation guideline's first principle is "do not label the highest note as
  melody by default"; a baseline that ranked pitch highest would just be B0.
- INNER_VOICE is a residual class, per the 2026-08-12 ruling: it may only win
  when neither COUNTER_MELODY nor ACCOMPANIMENT applies. Enforced by a cap in
  ``_apply_inner_voice_residual``, not by hoping the weights work out.
"""
from __future__ import annotations

import math
from typing import Any

from role_model.notes import context_notes, relative_quantities
from src.features.role_features import extract_voice_features

# Seconds of the same track taken either side of a note as its context.
CONTEXT_WINDOW = 1.0
# Softmax temperature: below 1 sharpens the distribution.
TEMPERATURE = 0.5
# Top-two probability gap under which the note is called AMBIGUOUS_NONE.
DEFAULT_AMBIGUOUS_MARGIN = 0.10
# INNER_VOICE may only win when both COUNTER_MELODY and ACCOMPANIMENT score
# below this. Raising it makes INNER_VOICE easier to reach.
INNER_RESIDUAL_FLOOR = 0.0
EPS = 1e-6

SUBSTANTIVE_ROLES = (
    "PRIMARY_MELODY",
    "COUNTER_MELODY",
    "ACCOMPANIMENT",
    "BASS",
    "ORNAMENT",
    "FILL_TRANSITION",
    "INNER_VOICE",
)

# Every signal is normalised to 0..1 before weighting, so the weights are
# directly comparable to one another.
WEIGHTS: dict[str, dict[str, float]] = {
    "PRIMARY_MELODY": {
        "phrase_continuity": 1.2,   # a melody is a phrase you can follow
        "long_note": 0.8,           # melodies breathe; figuration does not
        "stepwise": 0.6,            # singable lines mostly move by step
        "top_voice_fraction": 0.5,  # weak on purpose: see module docstring
        "arpeggio": -1.0,           # broken chords are texture, not tune
        "crowd": -0.8,              # a melody is usually one line, not a stack
        "repetition": -0.4,
    },
    "COUNTER_MELODY": {
        "phrase_continuity": 1.0,   # it is a melody too, just not the main one
        "crowd": 0.6,               # it only exists against something else
        "stepwise": 0.5,
        "long_note": 0.3,
        "top_voice_fraction": -0.9,  # if it were on top it would be the melody
    },
    "ACCOMPANIMENT": {
        "chord_tone": 1.0,          # harmonic filler sticks to chord tones
        "onset_regularity": 0.9,    # accompaniment keeps the pulse
        "arpeggio": 0.8,
        "crowd": 0.6,
        "phrase_continuity": -0.9,  # support does not form phrases
        "top_voice_fraction": -0.5,
    },
    "BASS": {
        "register_low": 1.3,        # the defining property
        "bottom_voice_fraction": 0.9,
        "long_note": 0.7,
        "strong_beat": 0.5,         # roots land on strong beats
        "pitch_percentile": -0.8,
    },
    "ORNAMENT": {
        "short_note": 1.1,          # ornaments are brief by definition
        "leap": 0.7,
        "pitch_percentile": 0.6,    # they tend to sit above the line
        "phrase_continuity": -0.7,
    },
    "FILL_TRANSITION": {
        "scale_run": 1.2,           # runs connecting phrases
        "short_note": 0.6,
        "silence": 0.4,             # fills live in the gaps
        "chord_tone": -0.6,
    },
    "INNER_VOICE": {
        "crowd": 0.6,               # only meaningful inside a texture
        "register_mid": 0.5,
    },
}


def _signals(note: dict[str, Any], feats: dict[str, Any], rel: dict[str, float]) -> dict[str, float]:
    """Map features and note-relative quantities onto one 0..1 scale."""
    def unit(value: Any, default: float = 0.0) -> float:
        if value is None:
            return default
        return min(max(float(value), 0.0), 1.0)

    long_note = min(max(note["duration"], 0.0) / 1.0, 1.0)
    percentile = unit(rel["pitch_percentile"], 0.5)
    return {
        "top_voice_fraction": unit(rel["top_voice_fraction"]),
        "bottom_voice_fraction": unit(rel["bottom_voice_fraction"]),
        "pitch_percentile": percentile,
        "crowd": min(rel["concurrency"] / 4.0, 1.0),
        "register_low": 1.0 - unit(feats.get("register_position"), 0.5),
        "register_mid": 1.0 - abs(percentile - 0.5) * 2.0,
        "long_note": long_note,
        "short_note": 1.0 - long_note,
        "phrase_continuity": unit(feats.get("phrase_continuity")),
        "stepwise": unit(feats.get("stepwise_motion_ratio")),
        "leap": unit(feats.get("leap_ratio")),
        "arpeggio": unit(feats.get("arpeggio_likelihood")),
        "scale_run": unit(feats.get("scale_run_likelihood")),
        "chord_tone": unit(feats.get("chord_tone_ratio")),
        "onset_regularity": unit(feats.get("onset_regularity")),
        "repetition": unit(feats.get("repetition_ratio")),
        "silence": unit(feats.get("silence_ratio")),
        "strong_beat": unit(feats.get("strong_beat_ratio")),
    }


def _apply_inner_voice_residual(scores: dict[str, float]) -> dict[str, float]:
    """Hold INNER_VOICE below its two alternatives unless both are inactive.

    The 2026-08-12 ruling makes INNER_VOICE a residual class precisely because
    it would otherwise absorb most of ACCOMPANIMENT in dense piano writing.
    """
    rival = max(scores["COUNTER_MELODY"], scores["ACCOMPANIMENT"])
    if rival >= INNER_RESIDUAL_FLOOR:
        scores = dict(scores)
        scores["INNER_VOICE"] = min(scores["INNER_VOICE"], rival - EPS)
    return scores


def _softmax(scores: dict[str, float]) -> dict[str, float]:
    highest = max(scores.values())
    exponentials = {role: math.exp((value - highest) / TEMPERATURE) for role, value in scores.items()}
    total = sum(exponentials.values()) or 1.0
    return {role: value / total for role, value in exponentials.items()}


def score_note(note: dict[str, Any], feats: dict[str, Any], rel: dict[str, float], margin: float) -> dict[str, Any]:
    signals = _signals(note, feats, rel)
    raw = {
        role: sum(weight * signals[name] for name, weight in weights.items())
        for role, weights in WEIGHTS.items()
    }
    probabilities = _softmax(_apply_inner_voice_residual(raw))

    ranked = sorted(probabilities.items(), key=lambda item: (-item[1], item[0]))
    top_gap = ranked[0][1] - ranked[1][1]
    ambiguity = max(0.0, 1.0 - top_gap / margin) if top_gap < margin else 0.0

    reported = {role: value * (1.0 - ambiguity) for role, value in probabilities.items()}
    reported["AMBIGUOUS_NONE"] = ambiguity
    role = "AMBIGUOUS_NONE" if top_gap < margin else ranked[0][0]
    return {
        "role": role,
        "confidence": round(reported[role], 6),
        "scores": {name: round(value, 6) for name, value in reported.items()},
    }


def predict(
    notes: list[dict[str, Any]],
    ambiguous_margin: float = DEFAULT_AMBIGUOUS_MARGIN,
) -> dict[str, dict[str, Any]]:
    relative = relative_quantities(notes)
    out: dict[str, dict[str, Any]] = {}
    for note in notes:
        context = context_notes(notes, note, CONTEXT_WINDOW)
        span = max((max(n["offset"] for n in context) - min(n["onset"] for n in context)), 1e-9)
        feats = extract_voice_features(context, voice_id=None, duration=span)
        out[note["note_id"]] = score_note(note, feats, relative[note["note_id"]], ambiguous_margin)
    return out
