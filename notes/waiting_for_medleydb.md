# Waiting For MedleyDB

## Status

MedleyDB full audio access has been requested but is not yet approved.

The project currently has:

- R1 source code cloned at commit `87bc0e6`.
- R1 MedleyDB checkpoint downloaded and validated.
- A working isolated `lead_inst` environment.
- Offline MERT initialization patch for loading the checkpoint without network.
- Synthetic multitrack forward pass through the full R1 model.
- One-click scripts ready for real MedleyDB data.

The project still lacks:

- Official MedleyDB audio stems.
- R1 preprocessed real audio segments.
- Real R1 prediction metrics on MedleyDB.

## Checkpoint Status

Checkpoint:

```text
/mnt/sdb/gm/zyh/music_role_arranger/checkpoints/r1/track_cls_medleydb.ckpt
```

Validation:

- Size: 1108.122 MB.
- SHA256: `880a02d1fa87eab4ac05e1fcbb260f50b9b583dc3296f1cbe573809c67e7da80`.
- PyTorch Lightning checkpoint: valid.
- State dict tensors: 223.
- State dict parameters: 96,807,836.
- Epoch: 0.
- Global step: 1121.
- Loaded model class: `MertSoloDetectorChattnChcls`.
- GPU eval load: successful.

## Synthetic Forward Status

Synthetic forward is successful and only verifies engineering compatibility.

- Input: `[1, 4, 120320]`.
- Track 0: mix.
- Track 1-3: synthetic stems.
- Sample rate: 24000.
- Segment duration: 5 seconds plus R1's 320-sample right pad.
- Logits: `[1, 375, 28]`.
- NaN/Inf: none.

Synthetic output is not a music evaluation and cannot replace formal R1 reproduction.

## Command To Run After MedleyDB Arrives

After official MedleyDB audio is placed under:

```text
/mnt/sdb/gm/zyh/music_role_arranger/data/medleydb/raw
```

run:

```bash
cd /mnt/sdb/gm/zyh/music_role_arranger
conda run -n lead_inst python scripts/prepare_medleydb_for_r1.py \
  --medleydb-root data/medleydb/raw \
  --r1-metadata external/LeadInstrumentDetection/datasets/MedleyDB/v1_segmented/metadata_splitted.json \
  --output-root data/r1_medleydb/v1_segmented \
  --limit-songs 1 && \
scripts/run_phase0b_once_data_ready.sh
```

For a specific song:

```bash
SONG_ID=AimeeNorwich_Child scripts/run_phase0b_once_data_ready.sh
```

## Formal Reproduction Completion Standard

Do not mark R1 reproduction complete until all are true:

1. Official MedleyDB audio stems are available from a licensed source.
2. At least one MedleyDB song is preprocessed into R1 5-second segments.
3. `inspect_r1_sample.py` confirms real tensor shapes and labels.
4. `run_r1_inference.py` runs on real audio.
5. R1 predictions are converted into local `roles.json`.
6. GT-vs-prediction timeline is generated.
7. Minimal metrics are computed:
   - frame accuracy
   - macro F1
   - per-label F1
   - switch frequency
8. Failures are reviewed and added to `r1_failure_analysis.md`.

## Sample Data Policy

MedleyDB sample data may only be used if it comes from an official MedleyDB
source and includes license/source information.

If a sample song has no R1 official ground truth:

- mark outputs as `pipeline_demo`;
- do not compute accuracy/F1;
- do not claim R1 reproduction is complete.

