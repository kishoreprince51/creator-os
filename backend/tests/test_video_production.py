"""Real-media end-to-end tests for the video-production pipeline.

These tests generate genuine MP4 files with FFmpeg/ffprobe and run the actual
pipeline through the HTTP API. No rendering is mocked.
"""
import shutil
import subprocess

import pytest

from app.services import ffmpeg_service as ff
from app.services.media_storage import storage_root
from app.services.speech_adapter import speech_adapter


@pytest.fixture(scope="module")
def e2e_media():
    root = storage_root().resolve()
    d = root / "e2e_test"
    d.mkdir(parents=True, exist_ok=True)
    a = d / "a.mp4"
    b = d / "b.mp4"
    clip = d / "clip.mp4"

    def run(cmd):
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        assert r.returncode == 0, r.stderr[-600:]

    run([ff.FFMPEG, "-y", "-f", "lavfi", "-i", "testsrc=duration=2:size=320x240:rate=30",
         "-f", "lavfi", "-i", "sine=frequency=440:duration=2", "-c:v", "libx264",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(a)])
    run([ff.FFMPEG, "-y", "-f", "lavfi", "-i", "smptebars=duration=2:size=320x240:rate=30",
         "-f", "lavfi", "-i", "sine=frequency=660:duration=2", "-c:v", "libx264",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(b)])
    run([ff.FFMPEG, "-y", "-i", str(a), "-i", str(b), "-filter_complex",
         "[0:v][0:a][1:v][1:a]concat=n=2:v=1:a=1[v][a]", "-map", "[v]", "-map", "[a]",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(clip)])
    yield "e2e_test/clip.mp4"
    shutil.rmtree(d, ignore_errors=True)


def test_probe_and_scene_detection_on_real_media(client, e2e_media):
    probe = client.post("/api/v1/video-production/probe", json={"path": e2e_media})
    assert probe.status_code == 200
    data = probe.json()
    assert data["status"] == "OK"
    assert data["data"]["video_streams"] >= 1
    assert data["data"]["duration"] > 3.0

    scenes = client.post("/api/v1/video-production/scenes/detect", json={"input_path": e2e_media})
    assert scenes.status_code == 200
    body = scenes.json()
    assert body["status"] == "OK", body
    assert body["engine"] in ("pyscenedetect", "ffmpeg")
    assert body["scene_count"] >= 2
    for s in body["scenes"]:
        assert s["end"] > s["start"]
        if "thumbnail" in s:
            assert (storage_root().resolve() / s["thumbnail"]).exists()


def test_opentimelineio_roundtrip(client):
    timeline = {
        "name": "Demo",
        "fps": 30,
        "tracks": [
            {"kind": "Video", "name": "V1", "clips": [
                {"name": "clip1", "media_reference": "e2e_test/clip.mp4", "start": 0, "duration": 2},
                {"name": "clip2", "media_reference": "e2e_test/clip.mp4", "start": 2, "duration": 2},
            ]},
            {"kind": "Audio", "name": "A1", "clips": [
                {"name": "voice", "media_reference": "voice.wav", "start": 0, "duration": 4},
            ]},
        ],
    }
    exp = client.post("/api/v1/video-production/timeline/export-otio", json={"timeline": timeline})
    assert exp.status_code == 200
    eb = exp.json()
    assert eb["status"] == "OK"
    assert "otio" in eb

    imp = client.post("/api/v1/video-production/timeline/import-otio", json={"otio": eb["otio"]})
    assert imp.status_code == 200
    ib = imp.json()
    assert ib["status"] == "OK"
    tracks = ib["timeline"]["tracks"]
    assert len(tracks) == 2
    assert len(tracks[0]["clips"]) == 2
    assert len(tracks[1]["clips"]) == 1


def test_speech_capabilities_and_estimated_srt(client):
    caps = client.get("/api/v1/video-production/speech/capabilities")
    assert caps.status_code == 200
    body = caps.json()
    for key in ("faster_whisper", "whisperx", "indic_voice", "openvoice"):
        assert key in body
    assert body["faster_whisper"]["status"] in ("AVAILABLE", "NOT_INSTALLED")

    srt = speech_adapter.srt_from_script("Solar power saves money every month for families.", 6.0)
    assert srt["status"] == "OK"
    assert srt["method"] == "estimated"
    assert "-->" in srt["srt"]
    assert len(srt["segments"]) >= 1


def test_provider_health_is_honest(client):
    r = client.get("/api/v1/video-production/providers/health")
    assert r.status_code == 200
    body = r.json()
    assert body["scene_detection"]["available"] is True
    assert body["opentimelineio"]["available"] is True
    assert body["comfyui"]["status"] in ("NOT_CONFIGURED", "AVAILABLE", "UNREACHABLE", "CONFIGURED")


def test_pipeline_end_to_end_real_media(boss_client, e2e_media):
    r = boss_client.post("/api/v1/video-production/pipeline/run", json={
        "input_path": e2e_media,
        "options": {
            "preset": "shorts",
            "title": "Solar power for homes",
            "caption_text": "Clean solar energy saves money every month.",
        },
    })
    assert r.status_code == 200, r.text
    run = r.json()
    assert run["status"] == "AWAITING_APPROVAL", run
    kinds = {a["kind"]: a for a in run["artifacts"]}
    assert kinds["probe"]["status"] == "OK"
    assert kinds["scene_detection"]["status"] == "OK"
    assert kinds["render"]["status"] in ("PASS", "PASS_WITH_WARNINGS")
    assert kinds["technical_qa"]["status"] in ("PASS", "PASS_WITH_WARNINGS")
    assert kinds["boss_approval"]["status"] == "PENDING"
    assert kinds["publishing"]["status"] == "BLOCKED"
    assert run["approval_id"]

    # Read back from persistent storage.
    got = boss_client.get(f"/api/v1/video-production/pipeline/runs/{run['id']}")
    assert got.status_code == 200
    assert got.json()["status"] == "AWAITING_APPROVAL"

    # Verify the rendered output with ffprobe (vertical, has audio).
    out_file = storage_root().resolve() / run["output_path"]
    assert out_file.exists() and out_file.stat().st_size > 0
    probe = subprocess.run([ff.FFPROBE, "-v", "quiet", "-print_format", "json", "-show_streams", str(out_file)],
                           capture_output=True, text=True, timeout=60)
    assert probe.returncode == 0
    import json as _json
    streams = _json.loads(probe.stdout)["streams"]
    v = [s for s in streams if s["codec_type"] == "video"][0]
    a = [s for s in streams if s["codec_type"] == "audio"]
    assert (v["width"], v["height"]) == (1080, 1920)
    assert len(a) >= 1

    # Boss approval was recorded but is not auto-approved.
    approval_id = run["approval_id"]
    assert approval_id


def test_pipeline_compliance_blocks_content(boss_client, e2e_media):
    r = boss_client.post("/api/v1/video-production/pipeline/run", json={
        "input_path": e2e_media,
        "options": {"preset": "square", "title": "how to kill", "caption_text": "dangerous instructions here"},
    })
    assert r.status_code == 200, r.text
    run = r.json()
    assert run["status"] == "BLOCKED", run
    assert run["approval_id"] is None
    kinds = {a["kind"] for a in run["artifacts"]}
    assert "boss_approval" not in kinds


def test_workflow_restart_recovery_and_stage_retry(boss_client, e2e_media):
    from app.database import SessionLocal
    from app.models import WorkflowRun
    from app.services import workflow as wf_service

    r = boss_client.post("/api/v1/workflows", json={"instruction": "Create a short about restart recovery", "auto_start": False})
    assert r.status_code == 200, r.text
    wid = r.json()["id"]
    db = SessionLocal()
    try:
        wf = db.query(WorkflowRun).filter(WorkflowRun.id == wid).first()
        wf.status = "RUNNING"
        wf.stages[0].status = "RUNNING"
        db.commit()
        res = wf_service.recover_interrupted_workflows(db)
        assert res["interrupted"] >= 1
        db.refresh(wf)
        assert wf.status == "INTERRUPTED"
        assert wf.stages[0].status == "FAILED"
        assert wf.stages[0].error_code == "APP_RESTART"
        ok, msg = wf_service.retry_stage(db, wf, wf.stages[0].stage_key)
        assert ok
        db.refresh(wf)
        assert wf.stages[0].status == "PENDING"
    finally:
        db.close()
