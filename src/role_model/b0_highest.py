"""B0: the highest sounding note is the melody.

This is the baseline the Hard Set exists to break -- `hard_set_design.md` lists
"arpeggio crosses the primary melody register" and "ornament is louder or
higher than the melody" as required coverage, and `annotation_guideline.md`
opens its principles with "do not label the highest note as melody by default".
B0 does exactly that, so the failures are measurable rather than assumed.

A note is not simply "the top note at its onset": pitches cross mid-note. It is
called melody when it holds the top for at least half of its own duration.
"""
from __future__ import annotations

from typing import Any

from role_model.notes import relative_quantities

TOP_VOICE_THRESHOLD = 0.5


def predict(notes: list[dict[str, Any]], split_bass: bool = False) -> dict[str, dict[str, Any]]:
    """Return ``{note_id: {"role", "confidence", "scores"}}``.

    ``split_bass`` adds a second heuristic (the note holding the bottom is
    BASS). It is off by default: stacking heuristics blurs what B0 measures.
    """
    relative = relative_quantities(notes)
    out: dict[str, dict[str, Any]] = {}
    for note in notes:
        rel = relative[note["note_id"]]
        top = rel["top_voice_fraction"]
        if top >= TOP_VOICE_THRESHOLD:
            role, confidence = "PRIMARY_MELODY", top
        elif split_bass and rel["bottom_voice_fraction"] >= TOP_VOICE_THRESHOLD:
            role, confidence = "BASS", rel["bottom_voice_fraction"]
        else:
            role, confidence = "ACCOMPANIMENT", 1.0 - top
        out[note["note_id"]] = {
            "role": role,
            "confidence": round(min(max(confidence, 0.0), 1.0), 4),
            # B0 has no opinion beyond the two (or three) roles it can emit, so
            # it reports the decisive quantity rather than faking a full
            # distribution over the eight roles.
            "scores": {"PRIMARY_MELODY": round(top, 4), "ACCOMPANIMENT": round(1.0 - top, 4)},
        }
    return out
