# music_role_arranger

Dynamic music role recognition and controllable piano rearrangement prototype.

The current mainline is Phase 1: dynamic role annotation, Hard Set construction,
annotation tooling, rule features, and GPT teacher interfaces. The R1
LeadInstrumentDetection work is kept as a baseline branch while official
MedleyDB audio authorization is pending.

## Phase 1 Tools

Validate an annotation:

```bash
python scripts/validate_role_annotation.py data/examples/synthetic_role_annotation.json
```

Create a Hard Set manifest from the placeholder template:

```bash
python scripts/create_hard_set_manifest.py --output data/hard_set/manifests/hard_set.json
```

Ingest a local media file after `ffmpeg`/`ffprobe` are installed:

```bash
python scripts/ingest_media.py \
  --input /path/to/input.mp4 \
  --song-id example_001 \
  --output-root data/hard_set \
  --source "local file" \
  --license "record license here"
```

Ingest a local MIDI file:

```bash
python scripts/ingest_media.py \
  --input /path/to/sample.mid \
  --song-id hard_001_piano_register_crossing \
  --output-root data/hard_set \
  --source "user-provided MIDI" \
  --license "research use / user-owned"
```

Launch the annotation MVP after installing Streamlit in an isolated environment:

```bash
streamlit run apps/annotation_app.py
```

Predict note-level roles with a rule baseline (writes to the Silver layer):

```bash
PYTHONPATH=src python -m role_model.predict --baseline b0 --segment hard_002_arpeggio_or_scale_run
PYTHONPATH=src python -m role_model.predict --baseline b1 --segment hard_002_arpeggio_or_scale_run
```

Compare a Gold annotation against a prediction, note by note:

```bash
PYTHONPATH=src python -m role_model.compare \
  --gold data/hard_set/annotations/<id>.role_annotation.json \
  --pred data/annotations_silver/<id>.b1.role_annotation.json
```

List easy candidate windows to warm up on, excluding the Hard Set:

```bash
python scripts/select_warmup_segments.py --top 5
```

Extract rule features from music-analysis JSON:

```bash
python scripts/extract_role_features.py \
  --input data/examples/example_analysis.json \
  --output data/examples/example_features.json
```

Build a GPT teacher context without calling any API:

```bash
python scripts/build_gpt_role_context.py \
  --analysis data/examples/example_analysis.json \
  --features data/examples/example_features.json \
  --output data/examples/example_gpt_context.json \
  --include-prompt
```

Export annotation layers:

```bash
python scripts/export_annotation_dataset.py \
  --kind gold \
  --annotations data/hard_set/annotations \
  --output-root data/hard_set/exports
```

Check annotation consistency:

```bash
python scripts/check_annotation_consistency.py \
  data/hard_set/annotations/hard_001_piano_register_crossing.role_annotation.json \
  --gold
```

Summarize the first annotation batch:

```bash
python scripts/summarize_annotation_batch.py \
  --annotations data/hard_set/annotations
```

## Tests

```bash
conda run -n lead_inst python -m pytest -q
```

Latest result: `14 passed`.

## Notes

- Main plan: `notes/project_plan.md`
- Phase 1 plan: `notes/phase1_role_annotation_plan.md`
- Hard Set design: `notes/hard_set_design.md`
- GPT teacher design: `notes/gpt_teacher_design.md`
- Progress log: `notes/progress_log.md`
- R1 waiting status: `notes/waiting_for_medleydb.md`
