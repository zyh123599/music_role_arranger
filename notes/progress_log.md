# Progress Log

## 2026-06-19

- Created project directory: `/mnt/sdb/gm/zyh/music_role_arranger/`.
- Imported Phase 0 plan from the planning document.
- Started Step 1: reproduce R1 Lead Instrument Detection.
- Added initial annotation guideline draft.
- Cloned R1 repo into `external/LeadInstrumentDetection`.
- Inspected R1 README, dataset classes, MedleyDB preprocessing, inference scripts, and released hparams.
- Confirmed R1 frame-level setting:
  - 5 second segments.
  - 2.5 second segment hop in MedleyDB metadata.
  - 75 Hz frame labels, 375 labels per segment.
  - Multitrack channel classification uses `0#mix.mp3` as channel 0 and predicts lead channel per frame.
- Confirmed local clone includes MedleyDB annotation JSON but not audio stems.
- Added local config copy: `configs/r1_track_cls_medley.local.yaml`.
- Added local dynamic role schema: `schemas/roles.schema.json`.
- Added R1-to-local bridge script: `scripts/r1_medley_to_roles.py`.
- Generated example output: `outputs/examples/AimeeNorwich_Child.roles.json`.
- Added smoke test: `scripts/smoke_test_r1_schema.py`.

Current blocker:

- Full R1 inference needs MedleyDB audio stems or a pre-segmented MedleyDB audio directory.
- Hugging Face checkpoint download for `LongshenOu/lead-inst-track-cls-medleydb` timed out during this session, so checkpoint path is still a placeholder in the local config.

Next:

1. Prepare a dedicated `lead_inst` conda environment; do not install R1 dependencies into existing music envs.
2. Download the released MedleyDB checkpoint and set `model.ckpt_fp`.
3. Obtain or point to MedleyDB v1 stems, then build `data/r1_medleydb/v1_segmented`.
4. Patch/wrap `infer.py` so `split`, output path, and channel-classification mode are CLI arguments.
5. Convert R1 frame predictions into `roles.json`.

## 2026-06-19 Phase 0-B

### 1. Server Environment Check

Commands executed:

```bash
nvidia-smi --query-gpu=name,memory.total,memory.free,driver_version --format=csv,noheader
nvidia-smi
nvcc --version
python3 --version
which python3
conda --version
which conda
df -h /mnt/sdb/gm/zyh /mnt/sdb /tmp
conda env list
python3 - <<'PY'
import urllib.request, time
urls=[
    'https://huggingface.co',
    'https://huggingface.co/LongshenOu/lead-inst-track-cls-medleydb',
    'https://github.com/Sonata165/LeadInstrumentDetection',
]
for u in urls:
    t=time.time()
    try:
        with urllib.request.urlopen(u, timeout=20) as r:
            print(u, r.status, '%.2fs'%(time.time()-t), r.geturl())
    except Exception as e:
        print(u, 'ERROR', type(e).__name__, str(e)[:200])
PY
```

Results:

- GPU: 2 x Tesla V100-PCIE-32GB.
- Free GPU memory at check time: about 32.5 GB per GPU.
- NVIDIA driver: 535.288.01.
- `nvidia-smi` CUDA runtime: 12.2.
- `nvcc`: CUDA 11.8, V11.8.89.
- Current shell Python: Python 3.10.20 from `/home/gm/anaconda3/envs/vllm/bin/python3`.
- Conda: 24.9.2 at `/home/gm/anaconda3/condabin/conda`.
- Disk: `/mnt/sdb` has about 575 GB free; `/tmp` on root has about 286 GB free.
- Existing relevant envs include `music_llm`, `torch2`, `amt_d3rm`, `amt_tk`, `amt_bd`, `amt_aria`; none were modified.
- Network check:
  - `https://huggingface.co`: `URLError [Errno 101] Network is unreachable`.
  - `https://huggingface.co/LongshenOu/lead-inst-track-cls-medleydb`: `URLError [Errno 101] Network is unreachable`.
  - `https://github.com/Sonata165/LeadInstrumentDetection`: timed out.

Implication:

- Local environment/data/schema work can continue.
- Author checkpoint download is currently blocked by network reachability, not by code.

### 2. Dedicated `lead_inst` Environment

Commands executed:

```bash
conda create -y -n lead_inst --clone amt_d3rm
conda run -n lead_inst python -m pip install mlconfig transformers==4.30.2 --timeout 20 --retries 1
mkdir -p envs
conda env export -n lead_inst > envs/environment.yml
conda run -n lead_inst python -m pip freeze > envs/requirements-lock.txt
conda run -n lead_inst python scripts/check_lead_inst_env.py
```

Files added:

- `scripts/check_lead_inst_env.py`
- `envs/environment.yml`
- `envs/requirements-lock.txt`

Validation result:

- Python: 3.10.20.
- Torch: 2.1.2+cu121.
- CUDA available: true.
- GPU: Tesla V100-PCIE-32GB.
- `torchaudio`: 2.1.2+cu121.
- `transformers`: 4.30.2.
- `lightning`: 2.6.1.
- `pytorch_lightning`: 2.6.1.
- `librosa`: 0.9.2.
- `soundfile`: 0.13.1.
- `mlconfig`: import OK.
- `sklearn`: 1.7.2.
- R1 core imports OK: `solo_datasets`, `lightning_model`, `solo_models`.
- R1 cross-dataset instrument tokenizer vocab size: 34.

Deviation from author README:

- Author recommends Python 3.7 + Torch 1.12.1/cu113.
- Offline conda cache did not contain Python 3.7 or PyTorch 1.12 packages.
- The created env is a local compatibility env cloned from `amt_d3rm`; it is isolated and does not modify `music_llm`, `torch2`, or existing AMT envs.

### 3. R1 Checkpoint Attempt

Author checkpoint information was verified from `external/LeadInstrumentDetection/share_checkpoints.py`:

- Repo: `LongshenOu/lead-inst-track-cls-medleydb`
- File in repo: `track_cls_medleydb.ckpt`
- Original uploaded local file name: `epoch=00-valid_f1=0.7527-valid_loss=0.7348.ckpt`

Files added:

- `scripts/download_r1_checkpoint.py`

Command attempted:

```bash
mkdir -p outputs/r1_reproduction/logs checkpoints/r1 checkpoints/hf_cache
conda run -n lead_inst python scripts/download_r1_checkpoint.py --retries 2 --sleep 5 \
  > outputs/r1_reproduction/logs/download_checkpoint.log 2>&1
```

Result:

- Command exceeded the 120 second execution timeout without receiving file metadata or file content.
- `checkpoints/r1/` only contains Hugging Face cache scaffolding; no `.ckpt` was downloaded.

Resume command when network is available:

```bash
cd /mnt/sdb/gm/zyh/music_role_arranger
conda run -n lead_inst python scripts/download_r1_checkpoint.py \
  --repo-id LongshenOu/lead-inst-track-cls-medleydb \
  --filename track_cls_medleydb.ckpt \
  --out-dir checkpoints/r1 \
  --cache-dir checkpoints/hf_cache \
  --retries 5 \
  --sleep 20
```

Manual fallback URL:

```bash
curl -L -C - \
  -o /mnt/sdb/gm/zyh/music_role_arranger/checkpoints/r1/track_cls_medleydb.ckpt \
  https://huggingface.co/LongshenOu/lead-inst-track-cls-medleydb/resolve/main/track_cls_medleydb.ckpt
```

Status:

- Author checkpoint is still missing, so true R1 model inference cannot be claimed complete.

### 4. MedleyDB Data Search and Directory Setup

Commands attempted:

```bash
find /mnt /data /home \( -iname '*MedleyDB*' -o -iname '*medleydb*' -o -iname '*AimeeNorwich_Child*' -o -iname '*AimeeNorwich*' \) 2>/dev/null
find /mnt/sdb/gm/zyh -maxdepth 6 \( -iname '*MedleyDB*' -o -iname '*medleydb*' -o -iname '*AimeeNorwich*' \) 2>/dev/null
find /mnt/sdb -maxdepth 5 \( -iname '*MedleyDB*' -o -iname '*medleydb*' -o -iname '*AimeeNorwich*' \) 2>/dev/null
find /data /home/gm -maxdepth 6 \( -iname '*MedleyDB*' -o -iname '*medleydb*' -o -iname '*AimeeNorwich*' \) 2>/dev/null
find /mnt/sdb/gm/zyh /home/gm -maxdepth 7 -type f \( -iname '*medley*.zip' -o -iname '*medley*.tar*' -o -iname '*AimeeNorwich*' -o -iname '*MIX.wav' -o -iname '*STEM*.wav' \) 2>/dev/null
```

Results:

- No MedleyDB stems, no `AimeeNorwich_Child` audio, and no MedleyDB archive were found.
- Only R1 repository metadata/figures were found under `external/LeadInstrumentDetection`.

Directories created:

```text
data/medleydb/{raw,stems,annotations,segments,metadata}
data/r1_medleydb/v1_segmented
outputs/r1_reproduction/{raw_predictions,roles_json,figures,audio_clips,metrics,logs}
```

Symlinks created:

```text
data/r1_medleydb/v1_segmented/metadata.json -> external/LeadInstrumentDetection/datasets/MedleyDB/v1_segmented/metadata.json
data/r1_medleydb/v1_segmented/metadata_seg.json -> external/LeadInstrumentDetection/datasets/MedleyDB/v1_segmented/metadata_seg.json
data/r1_medleydb/v1_segmented/metadata_splitted.json -> external/LeadInstrumentDetection/datasets/MedleyDB/v1_segmented/metadata_splitted.json
```

Files added:

- `data/medleydb/README.md`
- `scripts/inspect_r1_sample.py`

Sample inspection command:

```bash
conda run -n lead_inst python scripts/inspect_r1_sample.py --split test --index 0
```

Saved report:

- `outputs/r1_reproduction/metrics/sample_inspection.json`

Report summary:

- Split: `test`.
- Dataset metadata length: 1225 segments.
- First sample id: `AClassicEducation_NightOwl-0`.
- Expected audio dir:
  `data/r1_medleydb/v1_segmented/data/AClassicEducation_NightOwl/0`.
- Status: `missing_audio_dir`.

### 5. Local R1 Reproduction Wrappers

Files added:

- `scripts/run_r1_inference.py`
- `scripts/r1_predictions_to_roles.py`
- `scripts/evaluate_r1_predictions.py`
- `scripts/visualize_r1_timeline.py`
- `notes/r1_failure_analysis.md`

Visualization smoke test:

```bash
python3 scripts/visualize_r1_timeline.py \
  --ground-truth outputs/examples/AimeeNorwich_Child.roles.json \
  --prediction outputs/examples/AimeeNorwich_Child.roles.json \
  --out outputs/r1_reproduction/figures/AimeeNorwich_Child_gt_timeline.png
```

Output:

- `outputs/r1_reproduction/figures/AimeeNorwich_Child_gt_timeline.png`

Current Phase 0-B status:

- Environment: ready enough for R1 imports and GPU validation.
- Checkpoint: missing.
- Real MedleyDB audio: missing.
- True R1 inference: not run.
- Prediction-to-roles, metrics, and visualization scripts: scaffolded and ready for real predictions.

### 6. Checkpoint Located, Inspected, and Loaded

Checkpoint path:

```text
checkpoints/r1/track_cls_medleydb.ckpt
```

Inspection command:

```bash
conda run -n lead_inst python scripts/inspect_r1_checkpoint.py \
  --checkpoint checkpoints/r1/track_cls_medleydb.ckpt \
  --out outputs/r1_reproduction/metrics/checkpoint_inspection.json
```

Inspection result:

- Size: 1,161,950,173 bytes / 1108.122 MB.
- SHA256: `880a02d1fa87eab4ac05e1fcbb260f50b9b583dc3296f1cbe573809c67e7da80`.
- Valid PyTorch Lightning checkpoint.
- Top-level keys include `state_dict`, `hyper_parameters`, `epoch`, `global_step`, `callbacks`, `optimizer_states`, `lr_schedulers`, and `loops`.
- `state_dict` tensor count: 223.
- `state_dict` parameter count: 96,807,836.
- Epoch: 0.
- Global step: 1121.
- PyTorch Lightning version in checkpoint: 1.9.5.

Compatibility fix:

- `torch.load()` initially failed because the checkpoint references old `mlconfig.config.Config`.
- Added a minimal `mlconfig.config.Config` compatibility shim inside the isolated `lead_inst` environment.
- This does not modify existing project environments.

Model load command:

```bash
conda run -n lead_inst python scripts/verify_r1_checkpoint.py \
  --config configs/r1_track_cls_medley.local.yaml \
  --out outputs/r1_reproduction/metrics/checkpoint_load_report.json
```

Load result:

- Loaded via R1's `lightning_model.load_lit_model`.
- Model class: `MertSoloDetectorChattnChcls`.
- Lightning model class: `LitMertSoloChannel`.
- Device: CUDA.
- GPU: Tesla V100-PCIE-32GB.
- Eval mode: true (`model.training == false`).
- Total parameters: 96,807,836.
- Trainable parameters reported: 96,807,836.
- Peak CUDA memory during load: 1,551,787,008 bytes.
- Missing/unexpected keys: none exposed; strict Lightning load succeeded.

Offline MERT fix:

- R1 constructor calls `MERTModel.from_pretrained("m-a-p/MERT-v1-95M")`, which tries to reach Hugging Face.
- Added `scripts/r1_offline.py` to patch MERT initialization from local `MERTConfig()` because the R1 checkpoint already contains MERT weights.

### 7. Synthetic Multitrack Forward

Command:

```bash
conda run -n lead_inst python scripts/smoke_test_r1_checkpoint_forward.py \
  --config configs/r1_track_cls_medley.local.yaml \
  --out-report outputs/r1_reproduction/metrics/synthetic_forward_report.json \
  --out-pred outputs/r1_reproduction/raw_predictions/synthetic_prediction.pt
```

Result:

- Synthetic batch uses R1's real forward interface.
- Batch size: 1.
- Track count: 4.
- Track 0: mix.
- Tracks 1-3: synthetic stems.
- Sample rate: 24000.
- Input samples: 120,320 (`5s * 24000 + 24000/75`), matching R1 collate padding.
- Audio shape: `[1, 4, 120320]`.
- Instrument id shape: `[1, 4]`.
- Label shape: `[1, 375]`.
- Logits shape: `[1, 375, 28]`.
- Softmax probability shape: `[1, 375, 28]`.
- Frame count: 375, as expected.
- NaN/Inf: none.
- Max softmax sum deviation: `1.7881393432617188e-07`.
- Forward time: about 1.10s.
- Peak CUDA memory: 2,149,467,648 bytes.

Important:

- Synthetic output has no musicological meaning and is not an accuracy result.
- It only proves checkpoint/model/input/forward compatibility.

### 8. MedleyDB Official Sample Check

Search results:

- No local `MedleyDB_Sample` or similar archive was found.
- `https://medleydb.weebly.com/` returned HTTP 403 from this server.
- `https://github.com/marl/medleydb` is reachable, but it is code/metadata and not a substitute for licensed audio stems.

Policy:

- No unofficial or unclear audio source was used.
- Formal reproduction remains blocked on official MedleyDB audio approval.

### 9. One-Click Data/Inference Scripts and Tests

Files added:

- `scripts/prepare_medleydb_for_r1.py`
- `scripts/run_phase0b_once_data_ready.sh`
- `scripts/validate_roles_json.py`
- `tests/test_phase0b_scripts.py`
- `pytest.ini`
- `notes/waiting_for_medleydb.md`

Test command:

```bash
conda run -n lead_inst python -m pytest -q
```

Result:

- `4 passed`.

Note:

- Plain `pytest -q` was unavailable in the current shell.
- `pytest` was installed into the isolated `lead_inst` environment only.

## 2026-06-19 Phase 1 Mainline Start

R1 status was frozen as a baseline branch while waiting for licensed MedleyDB
audio. Mainline work moved to dynamic music role annotation and Hard Set tooling.

Files and directories added:

- `apps/annotation_app.py`
- `configs/role_annotation.yaml`
- `data/hard_set/{raw,audio,annotations,manifests,exports}`
- `data/examples/synthetic_role_annotation.json`
- `schemas/music_analysis.schema.json`
- `schemas/role_annotation.schema.json`
- `schemas/technique_annotation.schema.json`
- `schemas/gpt_role_judgement.schema.json`
- `scripts/ingest_media.py`
- `scripts/create_hard_set_manifest.py`
- `scripts/extract_annotation_segments.py`
- `scripts/validate_role_annotation.py`
- `scripts/build_gpt_role_context.py`
- `scripts/extract_role_features.py`
- `scripts/export_annotation_dataset.py`
- `src/annotation/storage.py`
- `src/features/role_features.py`
- `src/gpt_teacher/{build_context.py,prompts.py,parse_response.py}`
- `src/media/ingest.py`
- `src/schemas/{constants.py,validation.py}`
- `tests/test_phase1_mainline.py`
- `notes/phase1_role_annotation_plan.md`
- `notes/hard_set_design.md`
- `notes/gpt_teacher_design.md`

Implemented Phase 1 data hierarchy:

- Track.
- Voice Stream.
- Role.
- Technique.
- Theme.
- Handoff.

Implemented fixed first-pass enums:

- Roles: `PRIMARY_MELODY`, `COUNTER_MELODY`, `ACCOMPANIMENT`, `BASS`,
  `ORNAMENT`, `FILL_TRANSITION`, `INNER_VOICE`, `AMBIGUOUS_NONE`.
- Techniques: `LYRICAL_PHRASE`, `ARPEGGIO`, `BROKEN_CHORD`, `BLOCK_CHORD`,
  `ALBERTI_BASS`, `SCALE_RUN`, `CHROMATIC_RUN`, `OCTAVE_DOUBLING`,
  `REPEATED_NOTE`, `PEDAL_TONE`, `BASS_LINE`, `COUNTERPOINT`,
  `ORNAMENT_FIGURE`, `FILL`, `CADENTIAL_FIGURE`, `TREMOLO`, `OTHER`,
  `UNKNOWN`.
- Handoff types: `DIRECT`, `OVERLAP`, `CALL_RESPONSE`, `GRADUAL`,
  `AMBIGUOUS`.

Hard Set:

- Added `data/hard_set/manifests/hard_set_template.json`.
- Template contains 10 placeholder cases and no fake audio paths.
- Added `notes/hard_set_design.md`.

Media ingest:

- Added `scripts/ingest_media.py`.
- Supports local MP3/WAV/FLAC/MP4/MKV paths by design.
- Preserves raw input, writes master WAV and model mono WAV, computes SHA256,
  and writes a media manifest.
- No network download is performed.
- Current server check: `ffmpeg` and `ffprobe` are not installed, so encoded
  media ingest will return a clear error until those tools are installed.

Annotation app:

- Added `apps/annotation_app.py`.
- Supports song selection, audio playback when attached, segment creation,
  Track/Voice Stream creation, Role selection, Technique multiselect, Theme ID,
  Handoff marking, confidence, notes, validation, timeline table, draft save,
  JSON export, and version history.
- Installed `streamlit==1.58.0` into the isolated `lead_inst` environment.
- Refreshed `envs/environment.yml` and `envs/requirements-lock.txt`.

Rule features:

- Added `src/features/role_features.py` and `scripts/extract_role_features.py`.
- Supports JSON note-event input through `music_analysis.schema.json`.
- Extracts pitch statistics, density, onset regularity, duration, polyphony,
  velocity, strong-beat ratio, chord-tone placeholder, stepwise/leap ratios,
  monotonic run length, arpeggio/scale likelihood, repetition, phrase
  continuity, silence, temporary register crossing, and theme similarity
  placeholder.

GPT teacher:

- Added structured context builder, prompt contract, mock response, parser, and
  `.env.example`.
- No API call is made and no real key is stored.
- Parser rejects malformed JSON, missing fields, and illegal labels.

Dataset export:

- Added `scripts/export_annotation_dataset.py`.
- Exports `gold`, `gpt_assisted`, and `silver` into separate directories and
  does not mix or overwrite layers unless explicitly requested.

Test command:

```bash
conda run -n lead_inst python -m pytest -q
```

Result:

- `12 passed`.

## 2026-06-20 Phase 1 First Batch Closure Prep

Goal:

- Prepare the first real-data annotation loop:
  real sample import -> human annotation -> schema validation -> Gold export ->
  annotation-system review.

Environment:

- Installed FFmpeg into the isolated `lead_inst` conda environment only.
- `conda run -n lead_inst ffmpeg -version`:
  `ffmpeg version 8.0.1`.
- `conda run -n lead_inst ffprobe -version`:
  `ffprobe version 8.0.1`.
- Refreshed `envs/environment.yml`.
- Refreshed `envs/requirements-lock.txt`.

Sample directory check:

```bash
find data/hard_set/raw data/hard_set/audio data/examples -maxdepth 4 -type f | sort
```

Result:

- No user-provided real sample was found.
- Existing file only:
  `data/examples/synthetic_role_annotation.json`.
- No real annotation was created and no template was represented as completed
  data.

First batch planning files:

- Added `data/hard_set/manifests/first_batch_template.json`.
- Added `notes/first_annotation_batch.md`.
- Added `notes/first_annotation_protocol.md`.

The first batch template contains three placeholders:

- `hard_001_piano_register_crossing`.
- `hard_002_arpeggio_or_scale_run`.
- `hard_003_instrument_handoff`.

MIDI support:

- Added `src/media/midi_parser.py`.
- Added `scripts/ingest_midi.py`.
- Extended `scripts/ingest_media.py` / `src/media/ingest.py` so `.mid` and
  `.midi` inputs dispatch to the MIDI ingest path.
- MIDI ingest preserves raw MIDI, writes a normalized MIDI copy, extracts
  tempo, time signature, tracks, programs, channels, and note events.
- Outputs:
  - `data/hard_set/midi/<song_id>/<song_id>.mid`
  - `data/hard_set/note_events/<song_id>/<song_id>.note_events.json`
  - `data/hard_set/note_events/<song_id>/<song_id>.music_analysis.json`
  - `data/hard_set/manifests/<song_id>.midi_manifest.json`
- If `fluidsynth` or a SoundFont is unavailable, MIDI ingest records a clear
  preview-rendering note and still succeeds.

MIDI CLI smoke command:

```bash
conda run -n lead_inst python scripts/ingest_media.py \
  --input /tmp/.../sample.mid \
  --song-id smoke_midi \
  --output-root /tmp/music_role_arranger_midi_smoke \
  --source "synthetic smoke" \
  --license "synthetic"
```

Result:

- Succeeded.
- `media_type`: `midi`.
- `tempo`: `100.0`.
- `time_signature`: `4/4`.
- `note_count`: `1`.
- Preview WAV was skipped because `fluidsynth` or SoundFont was unavailable.

Annotation app workflow:

- Enhanced `apps/annotation_app.py` to show imported sample manifests.
- Added MIDI/note-event display:
  - note-event metadata;
  - track table;
  - track filter;
  - current note list;
  - simple piano-roll scatter plot;
  - current segment pitch range.
- Added `temporary_register_crossing` control.
- Added annotation status and annotator controls for draft/review/final flow.
- Save/reload/version history remains handled by `src/annotation/storage.py`.

Quality checks:

- Added `src/annotation/consistency.py`.
- Added `scripts/check_annotation_consistency.py`.
- Checks include role conflicts, missing/shared primary markings, handoff
  source/target existence, segment overlaps/gaps, register-crossing feature
  mismatch, GPT-vs-human overwrite risk, confidence bounds, and Gold ambiguity
  warnings.

Batch report:

- Added `scripts/summarize_annotation_batch.py`.
- Generated empty first-batch report because no real annotations exist yet:
  - `outputs/phase1_annotation/first_batch_report.json`
  - `outputs/phase1_annotation/first_batch_report.md`

Test command:

```bash
conda run -n lead_inst python -m pytest -q
```

Result:

- `14 passed`.

Important:

- This does not complete real annotation because no user-owned real sample has
  been provided yet.
- Synthetic smoke results remain engineering checks only.

## 2026-06-21 Animenz MIDI Inventory and Hard Segment Selection

Mainline only; R1 was not changed.

Input directory:

```text
/mnt/sdb/gm/zyh/music/data/animenz_processed/
```

Added scripts:

- `scripts/inventory_animenz_midi.py`
- `scripts/select_hard_segments_from_midi.py`

Inventory command:

```bash
conda run -n lead_inst python scripts/inventory_animenz_midi.py \
  --input-root /mnt/sdb/gm/zyh/music/data/animenz_processed \
  --out-csv outputs/phase1_annotation/animenz_midi_inventory.csv \
  --out-json outputs/phase1_annotation/animenz_midi_inventory.json
```

Inventory result:

- MIDI files: 404.
- Parsed successfully: 404.
- Parse errors: 0.
- Total duration: 118,883.80 seconds.
- Total notes: 576,011.
- Average note density across files: 5.093 notes/second.

Inventory outputs:

- `outputs/phase1_annotation/animenz_midi_inventory.csv`
- `outputs/phase1_annotation/animenz_midi_inventory.json`

Hard segment selection command:

```bash
conda run -n lead_inst python scripts/select_hard_segments_from_midi.py \
  --input-root /mnt/sdb/gm/zyh/music/data/animenz_processed \
  --out-csv outputs/phase1_annotation/animenz_hard_segment_candidates.csv \
  --out-json outputs/phase1_annotation/animenz_hard_segment_candidates.json \
  --manifest-out data/hard_set/manifests/animenz_first_batch_candidates.json \
  --audio-dir outputs/phase1_annotation/animenz_candidate_audio \
  --top-k 10
```

Selection result:

- Candidate windows: 11,403.
- Top 10 manifest:
  `data/hard_set/manifests/animenz_first_batch_candidates.json`.
- Candidate list:
  - `outputs/phase1_annotation/animenz_hard_segment_candidates.csv`
  - `outputs/phase1_annotation/animenz_hard_segment_candidates.json`

Top candidate examples:

1. `【Animenz】Melissa – 钢之炼金术师 OP1 钢琴版_accomp.mid`,
   270.0-290.0s. Reasons: high-register accompaniment, arpeggio/broken chord,
   possible melody in middle, inner voice complexity.
2. `【Animenz】一番の宝物 - Angel Beats! OST 钢琴版_melody.mid`,
   320.0-340.0s. Reasons: arpeggio/broken chord, possible melody in middle,
   inner voice complexity.
3. `【Animenz】为美好的世界献上祝福！OST组曲 钢琴版_accomp.mid`,
   340.0-360.0s. Reasons: high-register accompaniment, arpeggio/broken chord,
   octave doubling, possible melody in middle, inner voice complexity.

Preview rendering:

- MIDI clips for the Top 10 were exported to:
  `outputs/phase1_annotation/animenz_candidate_audio/`.
- WAV rendering was skipped because `fluidsynth` or a SoundFont is unavailable.
- This is recorded in `animenz_hard_segment_candidates.json` and the Top 10
  manifest.

Important:

- These candidates are not Gold labels.
- Feature-derived flags can seed Silver-style weak labels for technique and
  difficulty discovery, but melody/role labels still need human confirmation.

## 2026-07-07 FluidSynth Preview and First Batch Ingest

Environment:

- Installed `fluidsynth 2.5.1` into the isolated `lead_inst` conda environment
  via conda-forge.
- No usable FluidR3_GM download source was reachable (keymusician S3 disabled,
  OSUOSL/archive.org 404, no conda-forge soundfont package). Adopted the local
  `TimGM6mb.sf2` bundled with pretty_midi as the project SoundFont:
  `assets/soundfonts/TimGM6mb.sf2`.
- Refreshed `envs/environment.yml` and `envs/requirements-lock.txt`.

Code changes:

- `src/media/midi_parser.py`:
  - Added `assets/soundfonts/TimGM6mb.sf2` as the first default SoundFont
    candidate.
  - Fixed fluidsynth invocation argument order (`-F`/`-r` must precede the
    positional SoundFont/MIDI arguments, otherwise fluidsynth falls back to
    ALSA realtime output and fails on this headless server).
- Added `scripts/build_paired_segment_midi.py`: merges paired
  `*_melody.mid`/`*_accomp.mid` files into one two-track segment MIDI clipped
  to a time window. Track split is recorded as weak prior, not Gold.

Candidate previews:

- Rendered all 10 Animenz Top 10 candidate MIDI clips to WAV in
  `outputs/phase1_annotation/animenz_candidate_audio/` (gain 0.9, 44.1 kHz).

First batch ingest (3 segments, merged melody+accomp):

- `hard_001_piano_register_crossing`:
  Melissa 钢之炼金术师 OP1, 270-290s, 324 notes.
- `hard_002_arpeggio_or_scale_run`:
  一番の宝物 Angel Beats! OST, 320-340s, 56 notes.
- `hard_003_instrument_handoff`:
  为美好的世界献上祝福 OST组曲, 340-360s, 241 notes.
- Each ingested via `scripts/ingest_media.py` into `data/hard_set/`
  (midi, note_events, music_analysis, midi_manifest, preview WAV).
- Preview WAVs verified non-silent.
- Filled manifest written to `data/hard_set/manifests/first_batch.json`
  with status `ingested_awaiting_annotation`.

Tests:

- `conda run -n lead_inst python -m pytest -q`: `14 passed`.

Important:

- Human annotation has not started; these are ingested inputs, not labels.
- Next step: annotate the three segments in the Streamlit app
  (`conda run -n lead_inst streamlit run apps/annotation_app.py`).

## 2026-07-07 Annotation App: Multi-Voice Segments and Session Persistence

`apps/annotation_app.py` reworked so the first annotation batch is workable:

- Fixed a data-loss issue: the app reloaded the annotation from disk on every
  Streamlit rerun, so any segment/track/voice added since the last Save was
  silently dropped on the next widget interaction. The in-progress annotation
  now lives in `st.session_state` (`load_working_copy`), reloaded from disk only
  when the selected song changes.
- Segments tab rebuilt into a two-level builder:
  1. define one time window (start/end/section/no_unique);
  2. add multiple voice-role rows into a pending buffer;
  3. commit the buffer as one segment (`voices[]` with N entries).
  Previously each "Create Segment" click forced exactly one voice per segment.
- Added a per-window piano-roll preview inside the Segments tab.
- Committed segments are listed with per-segment delete buttons.
- Handoffs tab now captures `theme_id`.
- Created three annotation draft stubs, wired to preview audio + note events +
  weak-prior tracks/voices, all schema-valid:
  `data/hard_set/annotations/hard_00{1,2,3}_*.role_annotation.json`.

Tests: `conda run -n lead_inst python -m pytest -q` -> `14 passed`.

Next: annotate `hard_002` first as a schema/UX stress test.

## 2026-08-12 Repository Published and Terminology Ruled

Version control:

- Merged `feat/i18n-guided-ux` into `master` with `--no-ff`, then renamed the
  branch to `main` to match the remote default.
- Published to `git@github.com:zyh123599/music_role_arranger.git` (private).
  The repository had been created with an auto-generated README; that stub
  commit was overwritten by the local history. 92 files / 936K tracked; the
  1.1GB R1 checkpoints, `external/`, `outputs/` and the Animenz-derived
  `data/` stay excluded.

Terminology rulings (the 8 items `GLOSSARY_REVIEW.md` had flagged):

- Technique describes the writing, role describes the function, and the four
  same-named pairs are **not** linked. This was already implied by the schema:
  `segment_voice.role` is a single required value while `techniques` is an
  array.
- `INNER_VOICE` is a residual role: try `COUNTER_MELODY`, then
  `ACCOMPANIMENT`, and only then `INNER_VOICE`.
- `BROKEN_CHORD` vs `ARPEGGIO` is decided by whether the figure repeats
  unchanged under each harmony, with register span as a secondary cue. The
  criterion was chosen because a feature extractor can recompute it, so Silver
  weak labels and human Gold labels answer the same question.
- `OTHER` requires notes; `UNKNOWN` must stand alone in the technique list.
  Both are enforced as warnings in `src/annotation/consistency.py`, not in the
  schemas, which stay frozen.

Also in this pass:

- `notes/annotation_guideline.md` reconciled with `constants.py`: added the
  missing `INNER_VOICE`, replaced the four dead technique names, dropped the
  non-existent `LEAD`, and wrote down the decision orders. Two new tests pin
  both label lists to the enums so it cannot go stale again.
- Found that the glossary's 31 terms cover only ROLES + TECHNIQUES +
  HANDOFF_TYPES; `THEME_VARIANTS` (4) and `REASON_CODES` (10) have no
  definitions at all. Recorded in `TODO.md`; the generator now prints the gap.

Tests: `conda run -n lead_inst python -m pytest -q` -> `50 passed` (was 39).

Next: annotate `hard_002` in the wizard as the schema/UX stress test. The
terminology blocker is cleared.

## 2026-08-12 First Annotation Walkthrough and Tool Fixes

Walked the annotator through `hard_001` end to end. The wizard produced wrong
data at step 4, so annotation stopped and the tool was fixed instead.

What went wrong, in the order it was hit:

- The app opens on the read-only example, because `annotation_files()` sorted
  it first. Every control is inert there, which reads as a broken tool.
- Step 4 had a stage button and a commit button. Committing after each voice
  split one time window into two single-voice segments.
- The window end accepted 23s on a 20s clip. Neither the schema nor the
  consistency check bounded it.
- The bar-length presets are fixed second counts that never read the tempo.
- Voice streams could not be deleted, so the three seeded from the unreliable
  melody/accomp prior had to stay.
- There was no way to hear one track alone, which is the most direct way to
  tell a melody from an accompaniment.

All six are fixed, plus the technique multiselect now applies the UNKNOWN
exclusivity ruling before writing rather than warning afterwards. Display
layer and consistency checks only; no schema or export change. Details in
`CHANGES.md` §八.

Tests: 50 -> 56. The step-4 regression drives the real UI through
`streamlit.testing.v1.AppTest` and asserts one save yields one segment holding
every voice.

Not fixed, and now the most expensive gap: a saved window cannot be edited,
only deleted and redone. Correcting one wrong end time costs re-entering every
voice. Recorded in `TODO.md`.

Next: redo the `hard_001` annotation on the rebuilt step 4.

## 2026-08-12 Rule Baselines and the Note-Level Comparator

Annotation was paused after the walkthrough raised a fair objection: the Hard
Set is an evaluation set selected for ambiguity, and there was nothing to
evaluate. `src/role_model/`, `src/voice_streaming/`, `src/temporal_decode/`,
`src/theme_tracking/`, `src/arranger/` and `src/technique/` were all empty
directories. So the baselines came first.

Added under `src/role_model/`:

- `notes.py` derives note identity as `track_id:onset:pitch` (verified
  collision-free over all 621 notes of the three ingested segments) and
  computes the note-relative quantities `role_features.py` does not provide:
  `top_voice_fraction`, `bottom_voice_fraction`, `pitch_percentile`,
  `concurrency`. Without them every note in one context window would score
  identically and B1 would collapse to a per-voice labeller.
- `b0_highest.py` is the naive baseline the Hard Set exists to break. A note is
  the melody when it holds the top pitch for at least half of its own
  duration, not merely at its onset -- pitches cross mid-note, which is the
  failure `hard_001` was selected for. Everything else is ACCOMPANIMENT;
  `--b0-split-bass` adds a bottom-voice rule but is off by default so B0
  measures one heuristic, not two.
- `b1_rules.py` scores the existing rule features with hand-tuned weights.
  The weights are unvalidated priors and the module says so. Two project
  decisions are enforced in code rather than left to the numbers: being the
  top voice is deliberately weak evidence for PRIMARY_MELODY (else B1 is just
  B0), and INNER_VOICE is capped below COUNTER_MELODY and ACCOMPANIMENT per
  the 2026-08-12 ruling that made it a residual class.
- `emit.py` renders predictions into the *unchanged* v1 schema. Each note
  becomes one `segment.voices[]` entry whose `voice_id` is its note id, with
  the 8 role scores in `candidate_roles` (`source: "rule"`) and the real handle
  in `note_ids`. `voice_streams` is emitted empty, which is both honest and
  load-bearing: the validator only checks `voice_id` against declared streams
  when the list is non-empty. Nothing is written without passing validation.
- `compare.py` resolves both sides to `note_id -> role`. A prediction resolves
  through `note_ids`; a human annotation carrying only `voice_id` is expanded
  to that voice's notes inside the segment window. Entries resolving to no note
  are counted and printed rather than dropped -- dropping them would inflate
  agreement on precisely the contested notes.

`scripts/select_warmup_segments.py` lists easy non-Hard-Set windows. Two bugs
found by running it: the Hard Set manifest keys its entries under `samples`,
so the first version excluded nothing while printing a reassuring zero; and
sorting by difficulty score alone surfaces near-empty windows (8 notes in 20
seconds, polyphony 0.02), which are blank rather than easy. It now filters to
40-120 notes and excludes whole arrangements, not just the exact excerpts.
Both are pinned by tests.

The annotation app gained one thing only: sidebar import of an external JSON
as a draft, with status forced back to `draft` and `imported_from` recorded so
a Silver prediction can never pass as human work.

Baselines run on real data and validate:

- `hard_001` (324 notes): B0 gives PRIMARY_MELODY=129 / ACCOMPANIMENT=195;
  B1 gives ACCOMPANIMENT=142, AMBIGUOUS_NONE=100, PRIMARY_MELODY=64, BASS=10,
  COUNTER_MELODY=4, ORNAMENT=4.
- `hard_002` (56 notes): B0 gives 24/32; B1 gives BASS=17, COUNTER_MELODY=16,
  AMBIGUOUS_NONE=18, ACCOMPANIMENT=3, PRIMARY_MELODY=2.

B0 against B1 on `hard_002` agree on 3.6% of notes. That number measures
nothing about correctness -- neither side is ground truth -- it only shows the
comparator works and that the two baselines disagree almost everywhere.

Tests: 56 -> 74. Untouched as required: the five schemas,
`export_annotation_dataset.py`, `consistency.py`, `wizard.py`,
`role_features.py`, `terms.json`, and every wizard step.

Next: annotate one warm-up segment to Gold, then run compare for real. Until
then B1's weights are guesses with no evidence either way.

## 2026-08-12 First Warm-Up Segment Ingested

`warmup_001_pokemon_medley` -- Animenz "Gotta catch 'em all! + Pokemon OST
medley", 330.0-350.0s, melody+accomp merged into one two-track MIDI.

- 165 notes (melody 89 + accomp 76), 20.0s, detected tempo 200 BPM, 4/4.
- track_1 "melody" E4-B6, track_2 "accomp" C4-B5. The two ranges overlap
  heavily and the accompaniment's top sits above the melody's bottom, so the
  filename split is again no guide to what is audible.
- Preview WAV rendered. Draft created and schema-valid, with **empty
  `voice_streams`**: the piano_upper/inner/lower trio seeded into the earlier
  drafts came from the filenames, matched no audible line, and could not be
  deleted. Streams get defined by ear in step 3 instead.

Two further bugs in `select_warmup_segments.py`, both found by using it:

- An ingested segment is renamed on the way in, so the annotations directory
  cannot identify what was already taken -- the selector would have kept
  recommending this exact window. It now reads the structured provenance in
  `data/hard_set/raw/inbox/*.merge_report.json` (source paths plus the time
  window) and excludes by that.
- Each candidate row counts the notes of *one* file, but a segment is
  annotated as the merged pair, so the note filter was measuring half the real
  workload. Rows are now summed with their sibling window (94.7% of rows have
  one) and both the filter and the display use the merged count. The Pokemon
  window reads 165, matching what the merge actually produced, not 89.

Baselines on it: B0 gives PRIMARY_MELODY=62 / ACCOMPANIMENT=103. B1 gives
AMBIGUOUS_NONE=68, COUNTER_MELODY=64, BASS=11, PRIMARY_MELODY=9,
ACCOMPANIMENT=8, ORNAMENT=5 -- 9 primary melody notes out of 165 looks wrong
on its face, but there is no Gold yet to say so.

Tests: 74 -> 76.

Observation for the next pick: the top-ranked remaining candidates now have
polyphony around 0.03-0.42, meaning near-monophonic writing. A monophonic
passage makes a poor role-annotation exercise for the opposite reason to a
blank one -- everything is trivially the melody. A polyphony floor may be the
next filter this script needs.
