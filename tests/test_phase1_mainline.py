from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
import mido

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.create_hard_set_manifest import create_manifest
from scripts.export_annotation_dataset import export_dataset, load_annotations
from src.annotation.storage import load_annotation, save_annotation_versioned
from src.features.role_features import extract_features_from_analysis, extract_voice_features
from src.gpt_teacher.build_context import build_context
from src.gpt_teacher.parse_response import GPTParseError, parse_gpt_role_response
from src.gpt_teacher.prompts import MOCK_RESPONSE
from src.media.ingest import IngestError, ingest_media
from src.media.midi_parser import ingest_midi, parse_midi
from src.schemas.validation import ValidationError, load_json, validate_role_annotation


def test_role_annotation_schema_and_script():
    path = ROOT / "data/examples/synthetic_role_annotation.json"
    data = load_json(path)
    validate_role_annotation(data)
    proc = subprocess.run([sys.executable, "scripts/validate_role_annotation.py", str(path)], cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr


def test_hard_set_template_has_10_cases(tmp_path):
    out = tmp_path / "hard_set.json"
    create_manifest(out)
    data = json.loads(out.read_text())
    assert len(data["cases"]) == 10
    assert all(case["audio_path"] is None for case in data["cases"])


def test_annotation_save_reload_version_history(tmp_path):
    data = json.loads((ROOT / "data/examples/synthetic_role_annotation.json").read_text())
    out = tmp_path / "song.role_annotation.json"
    save_annotation_versioned(data, out)
    first = load_annotation(out)
    first["annotation"]["status"] = "final"
    save_annotation_versioned(first, out)
    second = load_annotation(out)
    assert second["annotation"]["version"] == 2
    assert list((tmp_path / "history").glob("song.role_annotation.*.json"))


def test_ingest_missing_ffmpeg_reports_clean_error(tmp_path, monkeypatch):
    wav = tmp_path / "input.wav"
    sf.write(wav, np.zeros(2400, dtype=np.float32), 24000)
    monkeypatch.setattr(shutil, "which", lambda name: None)
    try:
        ingest_media(wav, "synthetic_ingest", tmp_path / "hard_set")
    except IngestError as exc:
        assert "ffmpeg" in str(exc) or "ffprobe" in str(exc)
    else:
        raise AssertionError("expected IngestError when ffmpeg/ffprobe are missing")


def test_feature_extraction_cases():
    scale = [{"onset": i * 0.25, "duration": 0.2, "pitch": 60 + i, "velocity": 80, "voice_id": "scale"} for i in range(8)]
    arp_pitches = [48, 52, 55, 60, 64, 67]
    arp = [{"onset": i * 0.25, "duration": 0.2, "pitch": p, "velocity": 70, "voice_id": "arp"} for i, p in enumerate(arp_pitches)]
    chord = [{"onset": 0.0, "duration": 1.0, "pitch": p, "velocity": 75, "voice_id": "chord"} for p in [60, 64, 67]]
    pedal = [{"onset": i * 0.5, "duration": 0.45, "pitch": 36, "velocity": 60, "voice_id": "pedal"} for i in range(8)]
    crossing = [{"onset": i * 0.25, "duration": 0.2, "pitch": p, "voice_id": "cross"} for i, p in enumerate([48, 50, 52, 78, 53, 50])]
    lyrical = [{"onset": i * 0.6, "duration": 0.55, "pitch": p, "voice_id": "lyrical"} for i, p in enumerate([64, 65, 67, 69, 67, 65])]

    assert extract_voice_features(scale, "scale")["scale_run_likelihood"] > 0.7
    assert extract_voice_features(arp, "arp")["arpeggio_likelihood"] > 0.7
    assert extract_voice_features(chord, "chord")["polyphony"] > 0.9
    assert extract_voice_features(pedal, "pedal")["pitch_mean"] < 40
    assert extract_voice_features(crossing, "cross")["temporary_register_crossing"] is True
    assert extract_voice_features(lyrical, "lyrical")["phrase_continuity"] > 0.8


def test_feature_extraction_from_analysis_and_gpt_context():
    analysis = {
        "schema_version": "1.0.0",
        "song_id": "feature_demo",
        "duration": 4.0,
        "segments": [{"segment_id": "seg_1", "start": 0.0, "end": 4.0, "bar_start": 1, "bar_end": 2}],
        "tracks": [
            {
                "track_id": "violin",
                "name": "Violin",
                "notes": [{"onset": i * 0.5, "duration": 0.4, "pitch": 67 + i, "voice_id": "violin_1"} for i in range(4)],
            }
        ],
    }
    features = extract_features_from_analysis(analysis)
    context = build_context(analysis, features, segment_id="seg_1")
    assert context["candidate_voices"][0]["voice_id"] == "violin_1"
    assert "allowed_roles" in context


def test_gpt_response_parser_valid_and_invalid():
    valid = parse_gpt_role_response(json.dumps(MOCK_RESPONSE))
    assert valid["primary_candidates"][0]["voice_id"] == "violin_1"
    for bad in [
        "{not json",
        json.dumps({"primary_candidates": []}),
        json.dumps({**MOCK_RESPONSE, "role_assignments": [{"voice_id": "x", "role": "LEAD", "probability": 0.5}]}),
    ]:
        try:
            parse_gpt_role_response(bad)
        except GPTParseError:
            pass
        else:
            raise AssertionError("expected GPTParseError")


def test_export_dataset_layers(tmp_path):
    ann = json.loads((ROOT / "data/examples/synthetic_role_annotation.json").read_text())
    ann["annotation"]["status"] = "final"
    ann_path = tmp_path / "ann.json"
    ann_path.write_text(json.dumps(ann), encoding="utf-8")
    annotations = load_annotations([str(ann_path)])
    gold = export_dataset("gold", annotations, tmp_path / "exports")
    gpt = export_dataset("gpt_assisted", annotations, tmp_path / "exports")
    silver = export_dataset("silver", annotations, tmp_path / "exports")
    assert gold.parent.name == "gold"
    assert gpt.parent.name == "gpt_assisted"
    assert silver.parent.name == "silver"
    assert gold.read_text().count("\n") == 1


def write_test_midi(path: Path) -> None:
    mid = mido.MidiFile(ticks_per_beat=480)
    meta = mido.MidiTrack()
    meta.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(96), time=0))
    meta.append(mido.MetaMessage("time_signature", numerator=4, denominator=4, time=0))
    mid.tracks.append(meta)
    piano = mido.MidiTrack()
    piano.append(mido.MetaMessage("track_name", name="Piano", time=0))
    piano.append(mido.Message("program_change", program=0, channel=0, time=0))
    for pitch in [60, 64, 67, 72]:
        piano.append(mido.Message("note_on", note=pitch, velocity=80, channel=0, time=0))
        piano.append(mido.Message("note_off", note=pitch, velocity=0, channel=0, time=240))
    mid.tracks.append(piano)
    mid.save(path)


def test_midi_parse_and_ingest(tmp_path):
    midi_path = tmp_path / "sample.mid"
    write_test_midi(midi_path)
    parsed = parse_midi(midi_path, song_id="midi_demo")
    assert parsed["song_id"] == "midi_demo"
    assert parsed["time_signature"] == "4/4"
    assert parsed["tempo"] == 96
    assert len(parsed["note_events"]) == 4
    manifest = ingest_midi(midi_path, "hard_001", tmp_path / "hard_set", "user-provided MIDI", "research use")
    assert Path(manifest["midi_path"]).exists()
    assert Path(manifest["note_events_path"]).exists()
    assert manifest["note_count"] == 4
    via_media = ingest_media(midi_path, "hard_002", tmp_path / "hard_set_media", source="user-provided MIDI", license_text="research use")
    assert via_media["media_type"] == "midi"


def test_consistency_and_batch_summary(tmp_path):
    from scripts.summarize_annotation_batch import summarize
    from src.annotation.consistency import check_annotation_consistency

    ann = json.loads((ROOT / "data/examples/synthetic_role_annotation.json").read_text())
    ann_path = tmp_path / "ann.json"
    ann_path.write_text(json.dumps(ann), encoding="utf-8")
    report = check_annotation_consistency(ann)
    assert report["ok"] is True
    summary = summarize([str(ann_path)])
    assert summary["song_count"] == 1
    assert summary["segment_count"] == 1
    assert summary["role_distribution"]["PRIMARY_MELODY"] == 1
