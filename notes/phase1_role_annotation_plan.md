# Phase 1 Role Annotation Plan

## Objective

Phase 1 builds the mainline data and tooling layer for dynamic music role
recognition. It is independent from the R1 baseline branch while MedleyDB audio
authorization is pending.

The target pipeline is:

1. Import MP3/MP4/WAV/FLAC local media.
2. Extract or attach beats, bars, sections, chords, instruments, and note events.
3. Split music into annotatable segments.
4. Label Track, Voice Stream, Role, Technique, Theme, and Handoff separately.
5. Use rule features and GPT teacher suggestions as assistive evidence.
6. Preserve human final labels as Gold data.
7. Export Gold, GPT-assisted, and Silver datasets as separate layers.

## Data Hierarchy

- `Track`: source/instrument track such as violin, flute, piano, vocal, or bass.
- `Voice Stream`: local voice inside a track, such as `piano_upper_1` or
  `piano_lower_1`. A voice stream may start, stop, split, or cross another
  stream.
- `Role`: time-varying musical function of a voice stream.
- `Technique`: local pattern or playing/writing technique used as evidence.
- `Theme`: recurring musical material and its variants.
- `Handoff`: transfer of primary melody responsibility between voice streams.

## Fixed First-Pass Role Labels

- `PRIMARY_MELODY`
- `COUNTER_MELODY`
- `ACCOMPANIMENT`
- `BASS`
- `ORNAMENT`
- `FILL_TRANSITION`
- `INNER_VOICE`
- `AMBIGUOUS_NONE`

The schema allows multiple simultaneous `PRIMARY_MELODY` labels and segments
with no unique primary melody.

## First-Pass Technique Labels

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

## Current Phase 1 Artifacts

- Schemas:
  - `schemas/role_annotation.schema.json`
  - `schemas/technique_annotation.schema.json`
  - `schemas/music_analysis.schema.json`
  - `schemas/gpt_role_judgement.schema.json`
- Validation:
  - `scripts/validate_role_annotation.py`
- Media ingest:
  - `scripts/ingest_media.py`
- Annotation app:
  - `apps/annotation_app.py`
- Feature extraction:
  - `src/features/role_features.py`
  - `scripts/extract_role_features.py`
- GPT teacher interface:
  - `src/gpt_teacher/build_context.py`
  - `src/gpt_teacher/prompts.py`
  - `src/gpt_teacher/parse_response.py`
  - `scripts/build_gpt_role_context.py`
- Dataset export:
  - `scripts/export_annotation_dataset.py`

## Immediate Next Work

1. Install `ffmpeg` and `streamlit` in an isolated environment.
2. Select 2-3 legal Hard Set candidates.
3. Ingest local media with source/license metadata.
4. Create the first manual annotations in the Streamlit MVP.
5. Export the first Gold draft only after human review.

## Animenz MIDI Candidate Mining

The local Animenz processed MIDI directory has been mined for first-batch
annotation candidates:

```text
/mnt/sdb/gm/zyh/music/data/animenz_processed/
```

Artifacts:

- `scripts/inventory_animenz_midi.py`
- `scripts/select_hard_segments_from_midi.py`
- `outputs/phase1_annotation/animenz_midi_inventory.csv`
- `outputs/phase1_annotation/animenz_midi_inventory.json`
- `outputs/phase1_annotation/animenz_hard_segment_candidates.csv`
- `outputs/phase1_annotation/animenz_hard_segment_candidates.json`
- `data/hard_set/manifests/animenz_first_batch_candidates.json`

Results:

- 404 MIDI files.
- 404 parsed successfully.
- 11,403 candidate windows.
- Top 10 candidates were converted into a hard_set manifest draft.

Use these as annotation triage, not as final labels. The following can be weak
Silver signals:

- high note density;
- pitch range;
- arpeggio likelihood;
- scale-run likelihood;
- octave doubling likelihood;
- high-register accompaniment likelihood;
- possible melody-in-middle indicator;
- temporary register crossing candidate.

The following still require human confirmation:

- `PRIMARY_MELODY`;
- `COUNTER_MELODY`;
- exact Voice Stream split;
- theme identity;
- handoff boundaries;
- whether a high/arpeggiated/accompaniment line is actually melody.
