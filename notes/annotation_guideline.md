# Annotation Guideline Draft

This is an initial draft for Phase 0. It should be revised after inspecting R1
and trying 10 pilot songs.

## Core Units

- `Track`: an instrument or source track.
- `Stream`: a local note line inside a track or across a short window.
- `Role`: musical function of a stream in a segment.
- `Theme`: recurring melodic material, possibly transferred across instruments.
- `Handoff`: transfer of primary melody from one stream to another.

## Role Labels

- `PRIMARY_MELODY`: current core melody or theme-bearing stream.
- `COUNTER_MELODY`: independent secondary melody, response, or counterpoint.
- `ACCOMPANIMENT`: harmonic or rhythmic support.
- `BASS`: bass foundation or root-motion line.
- `ORNAMENT`: ornament, flourish, or short salient decorative figure.
- `FILL_TRANSITION`: fill, run, transition, or connective gesture.
- `AMBIGUOUS_NONE`: shared, ambiguous, or no unique primary melody.

## Technique Labels

- `ARPEGGIO`
- `SCALE_RUN`
- `BLOCK_CHORD`
- `REPEATED_PATTERN`
- `BASS_LINE`
- `OCTAVE_DOUBLING`
- `LYRICAL_PHRASE`
- `ORNAMENTAL_FIGURE`
- `FILL_OR_TRANSITION`
- `IMITATION_OR_COUNTERPOINT`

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
2. Are `PRIMARY_MELODY`, `LEAD`, and `COUNTER_MELODY` distinguishable?
3. Are handoff boundaries stable across annotators?
4. Which cases need `AMBIGUOUS_NONE`?
5. Which mistakes would a highest-pitch baseline make?

