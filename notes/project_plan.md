# Dynamic Music Role Recognition and Controllable Piano Rearrangement

Source document:
`/mnt/sdb/gm/zyh/动态音乐角色识别与可控钢琴重编曲_项目规划_v1.0.docx`

## Goal

Build a research prototype and interactive arrangement system:

1. Input MP3/MP4.
2. Extract beat, bars, sections, chords, instruments, and note events.
3. Build local streams and recognize techniques such as arpeggios, runs, bass lines, fills, and ornaments.
4. Track dynamic primary melody paths across instruments and voices.
5. Let the user confirm or edit the melody path.
6. Generate editable piano MIDI with controllable texture.

## Phase 0 MVP

Do not train a new large generation model first. Start from dynamic role recognition.

Phase 0 focuses on:

1. Reproduce R1 Lead Instrument Detection.
2. Confirm its annotation format, window length, and inference output.
3. Build unified JSON outputs:
   - `analysis.json`
   - `streams.json`
   - `roles.json`
   - `arrangement_request.json`
4. Prepare a small trial set from MedleyDB and URMP.
5. Produce per-bar candidate melody paths that can be auditioned.

## First Step

Download and reproduce:

- Paper: Lead Instrument Detection from Multitrack Music, Ou et al., ICASSP 2025
- Repo: https://github.com/Sonata165/LeadInstrumentDetection

Initial questions to answer:

1. What data format does the repo expect?
2. What annotation schema is used for lead labels?
3. What is the time/window resolution?
4. What command runs inference?
5. What output format is produced?
6. Can outputs be converted to this project's `roles.json`?

## Phase 0-B Status

The project now has wrappers for real R1 reproduction:

- Environment validation: `scripts/check_lead_inst_env.py`
- Checkpoint download: `scripts/download_r1_checkpoint.py`
- Sample inspection: `scripts/inspect_r1_sample.py`
- R1 inference wrapper: `scripts/run_r1_inference.py`
- Prediction conversion: `scripts/r1_predictions_to_roles.py`
- Minimal metrics: `scripts/evaluate_r1_predictions.py`
- Timeline visualization: `scripts/visualize_r1_timeline.py`

Current blockers:

1. MedleyDB audio stems are not present on the server.

Do not mark R1 reproduction complete until checkpoint, real audio, inference,
conversion, visualization, and metrics all run successfully.

Completed Phase 0-B preparation:

- R1 checkpoint downloaded, SHA256 checked, and loaded into the real model.
- Synthetic multitrack forward through the checkpoint succeeds.
- One-click data preparation and one-click reproduction scripts are ready.
- Local pytest suite passes.

Data-arrival command:

```bash
cd /mnt/sdb/gm/zyh/music_role_arranger
conda run -n lead_inst python scripts/prepare_medleydb_for_r1.py \
  --medleydb-root data/medleydb/raw \
  --r1-metadata external/LeadInstrumentDetection/datasets/MedleyDB/v1_segmented/metadata_splitted.json \
  --output-root data/r1_medleydb/v1_segmented \
  --limit-songs 1 && \
scripts/run_phase0b_once_data_ready.sh
```

## Phase 1 Mainline Status

R1 is now a waiting-for-MedleyDB baseline branch. The project mainline has moved
to dynamic role annotation, Hard Set construction, annotation tooling, rule
features, and GPT teacher interfaces.

Phase 1 adds:

- Rich role annotation schema:
  `schemas/role_annotation.schema.json`
- Technique schema:
  `schemas/technique_annotation.schema.json`
- Music analysis interchange schema:
  `schemas/music_analysis.schema.json`
- GPT judgement schema:
  `schemas/gpt_role_judgement.schema.json`
- Hard Set placeholder manifest:
  `data/hard_set/manifests/hard_set_template.json`
- Media ingest:
  `scripts/ingest_media.py`
- Annotation MVP:
  `apps/annotation_app.py`
- Rule feature extraction:
  `scripts/extract_role_features.py`
- GPT teacher context/prompt/parser:
  `scripts/build_gpt_role_context.py`
- Dataset export:
  `scripts/export_annotation_dataset.py`

The current Phase 1 focus is to choose and annotate the first 2-3 legal Hard Set
examples. Do not block this work on MedleyDB or expand R1 unless formal
MedleyDB audio arrives.

## Phase 1 First Batch Status (2026-07-07)

The first batch is ingested and waiting for human annotation:

- Three segments from the Animenz Top 10 candidates were merged
  (paired `_melody` + `_accomp` into two-track MIDI via
  `scripts/build_paired_segment_midi.py`) and ingested as
  `hard_001_piano_register_crossing` (Melissa, 270-290s, 324 notes),
  `hard_002_arpeggio_or_scale_run` (一番の宝物, 320-340s, 56 notes),
  `hard_003_instrument_handoff` (为美好的世界献上祝福 OST组曲, 340-360s,
  241 notes).
- Batch manifest: `data/hard_set/manifests/first_batch.json`
  (`ingested_awaiting_annotation`).
- fluidsynth 2.5.1 + `assets/soundfonts/TimGM6mb.sf2` render preview WAVs;
  all Top 10 candidate clips also have WAV previews.
- Next action is human annotation in the Streamlit app, starting with
  `hard_002`. See `notes/first_annotation_batch.md`.

## Phase 1 First Batch Readiness

The project is ready for the first real sample loop once user-owned media is
placed in `data/hard_set/raw/inbox/`.

Supported local inputs:

- MIDI: `.mid`, `.midi`
- Audio: `.wav`, `.flac`, `.mp3`
- Video: `.mp4`, `.mkv`
- Stems or multitrack directories for manual organization

First batch placeholders:

- `hard_001_piano_register_crossing`
- `hard_002_arpeggio_or_scale_run`
- `hard_003_instrument_handoff`

Core commands:

```bash
conda run -n lead_inst python scripts/ingest_media.py \
  --input data/hard_set/raw/inbox/your_file.mid \
  --song-id hard_001_piano_register_crossing \
  --output-root data/hard_set \
  --source "user-provided MIDI" \
  --license "research use / user-owned"

conda run -n lead_inst streamlit run apps/annotation_app.py

conda run -n lead_inst python scripts/check_annotation_consistency.py \
  data/hard_set/annotations/hard_001_piano_register_crossing.role_annotation.json \
  --gold

conda run -n lead_inst python scripts/export_annotation_dataset.py \
  --kind gold \
  --annotations data/hard_set/annotations \
  --output-root data/hard_set/exports \
  --overwrite

conda run -n lead_inst python scripts/summarize_annotation_batch.py \
  --annotations data/hard_set/annotations
```
