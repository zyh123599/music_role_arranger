from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def run(cmd):
    return subprocess.run(cmd, cwd=ROOT, check=True, capture_output=True, text=True)


def test_roles_schema_smoke():
    run([sys.executable, "scripts/smoke_test_r1_schema.py"])
    roles_path = ROOT / "outputs/examples/AimeeNorwich_Child.roles.json"
    run([sys.executable, "scripts/validate_roles_json.py", str(roles_path)])


def test_checkpoint_inspection_exists_and_valid():
    report_path = ROOT / "outputs/r1_reproduction/metrics/checkpoint_inspection.json"
    if not report_path.exists():
        run([
            "conda",
            "run",
            "-n",
            "lead_inst",
            "python",
            "scripts/inspect_r1_checkpoint.py",
            "--checkpoint",
            "checkpoints/r1/track_cls_medleydb.ckpt",
            "--out",
            str(report_path),
        ])
    report = json.loads(report_path.read_text())
    assert report["exists"] is True
    assert report["size_mb"] > 100
    assert report["sha256"] == "880a02d1fa87eab4ac05e1fcbb260f50b9b583dc3296f1cbe573809c67e7da80"
    assert report["state_dict_tensor_count"] > 0


def test_synthetic_forward_report_valid():
    report_path = ROOT / "outputs/r1_reproduction/metrics/synthetic_forward_report.json"
    if not report_path.exists():
        run([
            "conda",
            "run",
            "-n",
            "lead_inst",
            "python",
            "scripts/smoke_test_r1_checkpoint_forward.py",
        ])
    report = json.loads(report_path.read_text())
    assert report["audio_shape"] == [1, 4, 120320]
    assert report["logits_shape"] == [1, 375, 28]
    assert report["frame_count_ok"] is True
    assert report["finite_logits"] is True
    assert report["finite_probs"] is True
    assert report["prob_sum_max_deviation"] < 1e-5


def test_inspect_missing_audio_reports_cleanly():
    report_path = ROOT / "outputs/r1_reproduction/metrics/sample_inspection.json"
    subprocess.run(
        [
            "conda",
            "run",
            "-n",
            "lead_inst",
            "python",
            "scripts/inspect_r1_sample.py",
            "--split",
            "test",
            "--index",
            "0",
            "--out",
            str(report_path),
        ],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    report = json.loads(report_path.read_text())
    assert report["status"] in {"missing_audio_dir", "ok"}
    if report["status"] == "ok":
        assert report["batch_shapes"]["label"] == [1, 375]

