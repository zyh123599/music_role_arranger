# R1 Reproduction Notes

Target:

- `Lead Instrument Detection from Multitrack Music`
- Repo: `external/LeadInstrumentDetection`
- Commit inspected: `87bc0e6`

## What Is Included Locally

The cloned repository includes:

- Code for training, testing, inference, visualization, and MedleyDB preprocessing.
- MedleyDB lead annotations:
  - `datasets/MedleyDB/metadata_song.json`
  - `datasets/MedleyDB/v1_segmented/metadata.json`
  - `datasets/MedleyDB/v1_segmented/metadata_seg.json`
  - `datasets/MedleyDB/v1_segmented/metadata_splitted.json`

The repository does not include MedleyDB audio stems. Real inference requires
the original MedleyDB audio or pre-segmented audio directories.

## Core R1 Data Format

Segment length:

- 5 seconds.
- Segment hop appears to be 2.5 seconds in `metadata_seg.json`.

Frame label resolution:

- 75 Hz.
- Each 5 second segment has `5 * 75 = 375` labels.

Segment metadata after preprocessing:

```json
{
  "AClassicEducation_NightOwl-0": {
    "seg_audio_dir": "data/AClassicEducation_NightOwl/0",
    "annotations": [
      {
        "start": "00:00.000",
        "end": "00:05.000",
        "lead": "8#male_singer"
      }
    ],
    "original_start": "00:00.000",
    "original_end": "00:05.000",
    "split": "test"
  }
}
```

Expected segment audio directory:

```text
data/<song>/<segment_id>/
  0#mix.mp3
  <stem_id>#<instrument>.mp3
  ...
```

For channel classification:

- Input tensor: `[batch, n_channels, n_samples]`.
- Channel 0 is the mixture.
- Label value `0` means no lead / NA.
- Label value `1..n_channels` indexes the corresponding audio channel after
  `channel_names = ["na"] + audio_channel_names`.

For instrument classification:

- Label value is an instrument id from the repo tokenizer.

## Inference Entrypoints

Official test:

```bash
python lightning_test.py hparams/released/track_cls_medley.yaml
```

Prediction dump:

```bash
python infer.py hparams/released/track_cls_medley.yaml
```

Important caveat: `infer.py` hardcodes:

```python
chcls = True
split = "valid"
```

We should patch or wrap it later to expose `split` and output path as CLI flags.

## Released Checkpoints

README links:

- `LongshenOu/lead-inst-track-cls-medleydb`
- `LongshenOu/lead-inst-track-cls-mjn`
- `LongshenOu/lead-inst-track-cls-mjn-medleydb`
- `LongshenOu/guitar-solo-segment-cls-mjn`

Attempted to download `LongshenOu/lead-inst-track-cls-medleydb` through
`huggingface_hub`, but metadata/download requests timed out in this session.

## Environment Notes

The official Linux instructions use:

- Python 3.7
- Torch 1.12.1 + cu113
- `ffmpeg<5`
- `requirements.txt`

The requirements are old and include TensorFlow 2.11, Lightning 1.9.5, and
NumPy 1.21.6. Use a dedicated conda env. Do not install these into existing
music project environments.

Recommended env name:

```bash
conda create -n lead_inst python=3.7
```

## Current Blocker

R1 reproduction cannot be completed until at least one of these is available:

1. MedleyDB v1 audio stems, then run segmentation/preprocessing.
2. A pre-segmented MedleyDB directory matching R1 `metadata.json`.
3. A small synthetic segment directory for smoke-testing the model loader.

The annotation/schema part is not blocked and has been started.

## Phase 0-B Update — 2026-06-19

Environment:

- Created isolated conda env `lead_inst`.
- This is a compatibility env using Python 3.10.20 and Torch 2.1.2+cu121, not
  the author's Python 3.7/Torch 1.12 stack.
- Validation script: `scripts/check_lead_inst_env.py`.
- Exported files:
  - `envs/environment.yml`
  - `envs/requirements-lock.txt`

Checkpoint:

- Author upload script confirms file name:
  `track_cls_medleydb.ckpt` in repo
  `LongshenOu/lead-inst-track-cls-medleydb`.
- Download script added:
  `scripts/download_r1_checkpoint.py`.
- Download attempt timed out and no checkpoint was recovered.

Data:

- Server search found no MedleyDB stems, no `AimeeNorwich_Child` audio, and no
  MedleyDB archive.
- R1 metadata JSON has been symlinked into
  `data/r1_medleydb/v1_segmented/`.
- `scripts/inspect_r1_sample.py` confirms metadata can be loaded but the segment
  audio directory is missing.

Wrappers added:

- `scripts/run_r1_inference.py`
- `scripts/r1_predictions_to_roles.py`
- `scripts/evaluate_r1_predictions.py`
- `scripts/visualize_r1_timeline.py`

Current status:

- Real inference is still blocked by missing author checkpoint and missing
  MedleyDB audio.
- Schema conversion and visualization scaffolding are ready.

## Phase 0-B Checkpoint/Synthetic Update — 2026-06-19

Checkpoint:

- Standard path: `checkpoints/r1/track_cls_medleydb.ckpt`.
- Size: 1108.122 MB.
- SHA256: `880a02d1fa87eab4ac05e1fcbb260f50b9b583dc3296f1cbe573809c67e7da80`.
- State dict tensors: 223.
- State dict parameters: 96,807,836.
- Epoch: 0.
- Global step: 1121.

Compatibility issues resolved:

- Old checkpoint references `mlconfig.config.Config`; a compatibility shim was
  added inside the isolated `lead_inst` environment.
- R1 tries to download MERT config from Hugging Face during model construction;
  `scripts/r1_offline.py` patches MERT to initialize from local `MERTConfig()`,
  then Lightning loads the checkpoint's MERT weights.

Model load:

- Script: `scripts/verify_r1_checkpoint.py`.
- Output: `outputs/r1_reproduction/metrics/checkpoint_load_report.json`.
- Loaded class: `MertSoloDetectorChattnChcls`.
- Device: CUDA / Tesla V100-PCIE-32GB.
- Eval mode: successful.
- Peak load memory: about 1.55 GB.

Synthetic forward:

- Script: `scripts/smoke_test_r1_checkpoint_forward.py`.
- Output report: `outputs/r1_reproduction/metrics/synthetic_forward_report.json`.
- Raw tensor output: `outputs/r1_reproduction/raw_predictions/synthetic_prediction.pt`.
- Input: `[1, 4, 120320]`.
- Logits: `[1, 375, 28]`.
- No NaN/Inf.
- This verifies engineering compatibility only, not model accuracy.

Still blocked:

- Official MedleyDB audio is still unavailable.
- No real R1 inference/metrics on MedleyDB have been produced yet.
