# Annotation Guideline

Reconciled with `src/schemas/constants.py` on 2026-08-12, when the project
ruled on the eight open term boundaries. The label lists below are now the
complete enums, not the Phase-0 sample; `GLOSSARY_REVIEW.md` carries the full
bilingual definitions and the provenance of each one.

## Core Units

- `Track`: an instrument or source track.
- `Stream`: a local note line inside a track or across a short window.
- `Role`: musical function of a stream in a segment.
- `Theme`: recurring melodic material, possibly transferred across instruments.
- `Handoff`: transfer of primary melody from one stream to another.

## Role and Technique Are Different Questions

This is fixed by the schema, not by preference: `segment_voice` requires
exactly one `role` and carries `techniques` as an array. One function, many
ways of writing it.

- **Role** answers *what this voice is doing* in this segment. Exactly one.
- **Technique** answers *how it is written*. Zero or more.

Four techniques share a name with a role (`BASS_LINE`/`BASS`,
`COUNTERPOINT`/`COUNTER_MELODY`, `ORNAMENT_FIGURE`/`ORNAMENT`,
`FILL`/`FILL_TRANSITION`). **The same-named pairs are not linked.** Labelling
`BASS_LINE` does not oblige you to label the role `BASS`, or the reverse. A
voice whose role is `PRIMARY_MELODY` may still carry the `COUNTERPOINT`
technique; a voice whose role is `BASS` may be written as `ALBERTI_BASS` with
no `BASS_LINE` in sight.

Decide the role first, then the techniques.

## Role Labels

- `PRIMARY_MELODY`: current core melody or theme-bearing stream.
- `COUNTER_MELODY`: independent secondary melody, response, or counterpoint.
- `ACCOMPANIMENT`: harmonic or rhythmic support.
- `BASS`: bass foundation or root-motion line.
- `ORNAMENT`: ornament, flourish, or short salient decorative figure.
- `FILL_TRANSITION`: fill, run, transition, or connective gesture.
- `INNER_VOICE`: a stream sitting in register between the top voice and the
  bass. **Residual category** — see the order below.
- `AMBIGUOUS_NONE`: shared, ambiguous, or no unique primary melody.

### Order for deciding `INNER_VOICE`

`INNER_VOICE` is not a first choice. Register alone never justifies it. Test in
this order and stop at the first that holds:

1. Does the stream carry an independent, singable melodic contour? →
   `COUNTER_MELODY`.
2. Is it purely harmonic or rhythmic support? → `ACCOMPANIMENT`.
3. Neither, and it sits between the top voice and the bass? → `INNER_VOICE`.

Without this order `INNER_VOICE` swallows most of `ACCOMPANIMENT` in dense
piano arrangements, and the role distribution stops being informative.

## Technique Labels

The complete enum, in `constants.py` order:

- `LYRICAL_PHRASE`
- `ARPEGGIO`
- `BROKEN_CHORD`
- `BLOCK_CHORD`
- `ALBERTI_BASS`
- `SCALE_RUN`
- `CHROMATIC_RUN`
- `OCTAVE_DOUBLING`
- `REPEATED_NOTE`
- `PEDAL_TONE`
- `BASS_LINE`
- `COUNTERPOINT`
- `ORNAMENT_FIGURE`
- `FILL`
- `CADENTIAL_FIGURE`
- `TREMOLO`
- `OTHER`
- `UNKNOWN`

### `BROKEN_CHORD` versus `ARPEGGIO`

Primary test: **does the figure repeat unchanged under each successive
harmony?** If yes, `BROKEN_CHORD`. Register span is the secondary cue — a
broken chord usually stays within an octave.

`ARPEGGIO` is the one that unfolds continuously in one direction, spans more
than an octave, and does not reset per harmony.

The primary test is deliberately the one a feature extractor can recompute
(figure periodicity against harmonic rhythm), so Silver weak labels and human
Gold labels can be held to the same criterion. "Continuously unfolding" alone
is not decidable from the notes.

When the figure is specifically low–high–middle–high, prefer `ALBERTI_BASS`
over the generic `BROKEN_CHORD`.

### `OTHER` and `UNKNOWN`

- `OTHER` = recognised, but no label in the list fits. **Notes are required**:
  say what the writing is. The consistency check raises
  `TECHNIQUE_OTHER_WITHOUT_NOTES` otherwise. An `OTHER` with no notes is
  indistinguishable from `UNKNOWN` and cannot be revisited when the enum grows.
- `UNKNOWN` = could not tell. It **must stand alone**; pairing it with a
  technique you did recognise contradicts itself and raises
  `TECHNIQUE_UNKNOWN_NOT_EXCLUSIVE`.

## Annotation Principles

1. Do not label the highest note as melody by default.
2. Do not permanently label a whole track as melody; roles are time-varying.
3. Allow shared melody or ambiguity when the music does not support a unique label.
4. Use techniques as evidence, not absolute rules.
5. Prefer role changes at phrase, bar, or section boundaries unless strong evidence says otherwise.
6. Record uncertainty and hard cases instead of forcing a clean label.

## Pilot Questions

For each pilot song, record:

1. Does the label set cover all important cases?
2. Are `PRIMARY_MELODY` and `COUNTER_MELODY` distinguishable?
3. Are handoff boundaries stable across annotators?
4. Which cases need `AMBIGUOUS_NONE`?
5. Which mistakes would a highest-pitch baseline make?
