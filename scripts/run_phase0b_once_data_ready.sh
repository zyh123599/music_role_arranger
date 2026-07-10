#!/usr/bin/env bash
set -euo pipefail

ROOT="/mnt/sdb/gm/zyh/music_role_arranger"
cd "$ROOT"

CONFIG="${CONFIG:-configs/r1_track_cls_medley.local.yaml}"
SPLIT="${SPLIT:-test}"
LIMIT="${LIMIT:-1}"
SONG_ID="${SONG_ID:-}"

CKPT="checkpoints/r1/track_cls_medleydb.ckpt"
DATA_ROOT="data/r1_medleydb/v1_segmented"
META="$DATA_ROOT/metadata.json"

echo "[1/8] Environment check"
conda run -n lead_inst python scripts/check_lead_inst_env.py

echo "[2/8] Checkpoint inspection"
if [[ ! -s "$CKPT" ]]; then
  echo "Missing checkpoint: $CKPT"
  echo "Run: conda run -n lead_inst python scripts/download_r1_checkpoint.py --out-dir checkpoints/r1 --cache-dir checkpoints/hf_cache"
  exit 2
fi
conda run -n lead_inst python scripts/inspect_r1_checkpoint.py --checkpoint "$CKPT"

echo "[3/8] Checkpoint load"
conda run -n lead_inst python scripts/verify_r1_checkpoint.py --config "$CONFIG"

echo "[4/8] Data check"
if [[ ! -f "$META" ]]; then
  echo "Missing R1 metadata: $META"
  echo "Prepare data first with scripts/prepare_medleydb_for_r1.py"
  exit 3
fi
if [[ ! -d "$DATA_ROOT/data" ]]; then
  echo "Missing R1 segment audio directory: $DATA_ROOT/data"
  echo "Prepare data first, for example:"
  echo "conda run -n lead_inst python scripts/prepare_medleydb_for_r1.py --medleydb-root data/medleydb/raw --r1-metadata external/LeadInstrumentDetection/datasets/MedleyDB/v1_segmented/metadata_splitted.json --output-root data/r1_medleydb/v1_segmented --limit-songs 1"
  exit 4
fi

echo "[5/8] Inspect one sample"
conda run -n lead_inst python scripts/inspect_r1_sample.py --config "$CONFIG" --split "$SPLIT" --index 0

echo "[6/8] Run R1 inference"
PRED="outputs/r1_reproduction/raw_predictions/predictions_${SPLIT}_limit${LIMIT}.json"
conda run -n lead_inst python scripts/run_r1_inference.py --config "$CONFIG" --split "$SPLIT" --limit "$LIMIT" --out "$PRED"

echo "[7/8] Convert predictions to roles.json"
ROLES="outputs/r1_reproduction/roles_json/predictions_${SPLIT}_limit${LIMIT}.roles.json"
ARGS=(--predictions "$PRED" --metadata "$META" --out "$ROLES")
if [[ -n "$SONG_ID" ]]; then
  ARGS+=(--song-id "$SONG_ID")
fi
conda run -n lead_inst python scripts/r1_predictions_to_roles.py "${ARGS[@]}"
conda run -n lead_inst python scripts/validate_roles_json.py "$ROLES"

echo "[8/8] Metrics and timeline"
conda run -n lead_inst python scripts/evaluate_r1_predictions.py --predictions "$PRED" --out "outputs/r1_reproduction/metrics/predictions_${SPLIT}_limit${LIMIT}_metrics.json"

GT="outputs/examples/AimeeNorwich_Child.roles.json"
if [[ -f "$GT" ]]; then
  conda run -n lead_inst python scripts/visualize_r1_timeline.py --ground-truth "$GT" --prediction "$ROLES" --out "outputs/r1_reproduction/figures/predictions_${SPLIT}_limit${LIMIT}_timeline.png"
else
  echo "Skipping GT timeline: $GT not found"
fi

echo "Phase 0-B single-run pipeline complete."

