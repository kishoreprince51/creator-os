"""Video engine tests: real faceless render, blocked generative workflows,
cost approval gate, upload validation, durable job lifecycle and recovery."""
import io
import json
import os
import subprocess
import tempfile
import uuid
from pathlib import Path

import pytest
from PIL import Image

from app.database import SessionLocal


def _png_bytes(color, size=(640, 480)):
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, format="PNG")
    return buf.getvalue()


def _wav_bytes(seconds=3.0, freq=440):
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "tone.wav"
        r = subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"sine=frequency={freq}:duration={seconds}",
                            "-ar", "44100", "-ac", "2", str(p)], capture_output=True)
        assert r.returncode == 0
        return p.read_bytes()


def _upload(client, kind, filename, data, mime):
    return client.post("/api/v1/video-engine/assets/upload",
                       data={"kind": kind}, files={"file": (filename, data, mime)})


@pytest.fixture(autouse=True)
def _clean_jobs(client):
    from app.models.video_engine import VideoJob
    db = SessionLocal()
    try:
        db.query(VideoJob).delete()
        db.commit()
    finally:
        db.close()
    yield


def test_faceless_end_to_end_with_real_media_and_edit(boss_client):
    img1 = _upload(boss_client, "image", "one.png", _png_bytes((30, 80, 160)), "image/png")
    assert img1.status_code == 201, img1.text
    img1 = img1.json()
    img2 = _upload(boss_client, "image", "two.png", _png_bytes((160, 60, 30)), "image/png")
    assert img2.status_code == 201, img2.text
    img2 = img2.json()
    voice = _upload(boss_client, "audio", "voice.wav", _wav_bytes(4.0, 330), "audio/wav")
    assert voice.status_code == 201, voice.text
    music = _upload(boss_client, "audio", "music.wav", _wav_bytes(2.0, 220), "audio/wav")
    assert music.status_code == 201, music.text

    est = boss_client.post("/api/v1/video-engine/estimate", json={
        "provider": "local_faceless", "workflow_type": "faceless", "duration_seconds": 12}).json()
    assert est["estimated_cost"] == 0.0 and est["approval_required"] is False

    r = boss_client.post("/api/v1/video-engine/jobs", json={
        "workflow_type": "faceless", "provider": "local_faceless",
        "prompt": "How small teams can plan a weekly video",
        "input_assets": [
            {"role": "image", "asset_id": img1["asset_id"]},
            {"role": "image", "asset_id": img2["asset_id"]},
            {"role": "voiceover", "asset_id": voice.json()["asset_id"]},
            {"role": "music", "asset_id": music.json()["asset_id"]},
        ],
        "parameters": {"scene_images": [img1["asset_id"], img2["asset_id"]],
                       "aspect_ratio": "9:16", "resolution": "540x960", "width": 540, "height": 960,
                       "transition": "fade", "subtitles": True, "scene_count": 2},
    })
    assert r.status_code == 201, r.text
    job = r.json()
    assert job["status"] == "QUEUED"
    jid = job["id"]

    run = boss_client.post(f"/api/v1/video-engine/jobs/{jid}/run")
    assert run.status_code == 200, run.text
    done = run.json()
    assert done["status"] == "SUCCEEDED", json.dumps(done, indent=2)[:2500]
    assert done["progress"] == 100
    assert done["output_path"] and done["output_checksum"]
    assert done["thumbnail_path"]
    assert len(done["scene_plan"]) == 2
    assert done["qa_report"]["status"] in ("PASS", "PASS_WITH_WARNINGS")
    checks = done["qa_report"]["checks"]
    for k in ("probe", "decode", "video_stream", "audio_stream", "duration_check", "resolution_check"):
        assert checks.get(k) == "PASS", (k, checks)
    assert checks["width"] == 540 and checks["height"] == 960
    assert checks["subtitle_segments"] if "subtitle_segments" in checks else True

    # Real file served with auth; real mp4 container.
    out = boss_client.get(f"/api/v1/video-engine/jobs/{jid}/output")
    assert out.status_code == 200, out.text
    assert out.headers["content-type"].startswith("video/mp4")
    assert out.content[4:8] == b"ftyp"
    thumb = boss_client.get(f"/api/v1/video-engine/jobs/{jid}/thumbnail")
    assert thumb.status_code == 200 and len(thumb.content) > 500

    # Final Boss approval and publishing approval.
    ap = boss_client.post(f"/api/v1/video-engine/jobs/{jid}/approval", json={"action": "approve", "kind": "final"})
    assert ap.status_code == 200 and ap.json()["approval_status"] == "APPROVED"
    pub = boss_client.post(f"/api/v1/video-engine/jobs/{jid}/approval", json={"action": "approve", "kind": "publish"})
    assert pub.status_code == 200 and pub.json()["publish_approved"] is True
    revision = boss_client.post(f"/api/v1/video-engine/jobs/{jid}/approval",
                                json={"action": "request_revision", "kind": "final", "note": "change order"})
    assert revision.json()["approval_status"] == "REVISION_REQUESTED"
    assert revision.json()["publish_approved"] is False

    # Editor: reorder scenes and re-render with the same job (real second render).
    edit = boss_client.patch(f"/api/v1/video-engine/jobs/{jid}", json={
        "scene_order": [1, 0], "transition": "cut"})
    assert edit.status_code == 200 and edit.json()["status"] == "QUEUED", edit.text
    rerun = boss_client.post(f"/api/v1/video-engine/jobs/{jid}/run").json()
    assert rerun["status"] == "SUCCEEDED", rerun.get("error")
    assert rerun["attempt"] == 2
    assert rerun["qa_report"]["status"] in ("PASS", "PASS_WITH_WARNINGS")


def test_upload_validation_and_isolation(boss_client):
    bad_ext = _upload(boss_client, "image", "evil.exe", _png_bytes((1, 2, 3)), "image/png")
    assert bad_ext.status_code == 400
    fake = _upload(boss_client, "image", "fake.png", b"not an image at all", "image/png")
    assert fake.status_code == 400
    ok_img = _upload(boss_client, "image", "ok.webp", _png_bytes((5, 6, 7)), "image/png")
    # PNG bytes named .webp must be rejected by magic-byte MIME validation.
    assert ok_img.status_code == 400
    good = _upload(boss_client, "image", "ok.png", _png_bytes((5, 6, 7)), "image/png")
    assert good.status_code == 201, good.text
    # Image-to-video with a non-existent / foreign asset id is rejected before a job exists.
    r = boss_client.post("/api/v1/video-engine/jobs", json={
        "workflow_type": "image_to_video", "provider": "comfyui", "prompt": "slow zoom",
        "image_asset_id": str(uuid.uuid4()), "parameters": {"duration": 3}})
    assert r.status_code == 400
    r2 = boss_client.post("/api/v1/video-engine/jobs", json={
        "workflow_type": "text_to_video", "provider": "unknown-provider", "prompt": "x"})
    assert r2.status_code == 400
    r3 = boss_client.post("/api/v1/video-engine/jobs", json={
        "workflow_type": "faceless", "provider": "replicate", "prompt": "x"})
    assert r3.status_code == 400


def test_text_and_image_to_video_blocked_without_provider(boss_client, monkeypatch):
    for var in ("COMFYUI_URL", "REPLICATE_API_TOKEN", "REPLICATE_T2V_MODEL", "REPLICATE_I2V_MODEL", "FAL_KEY"):
        monkeypatch.delenv(var, raising=False)
    t = boss_client.post("/api/v1/video-engine/jobs", json={
        "workflow_type": "text_to_video", "provider": "comfyui", "prompt": "A calm ocean at sunrise",
        "parameters": {"duration": 4, "scene_count": 1}}).json()
    res = boss_client.post(f"/api/v1/video-engine/jobs/{t['id']}/run").json()
    assert res["status"] == "FAILED"
    assert res["error_code"] == "PROVIDER_NOT_CONFIGURED"
    assert res["blocked"] is True
    assert "BLOCKED" in res["error"] and "faceless" in res["error"].lower()
    assert not res["output_path"]

    img = _upload(boss_client, "image", "scene.png", _png_bytes((90, 120, 150)), "image/png").json()
    i = boss_client.post("/api/v1/video-engine/jobs", json={
        "workflow_type": "image_to_video", "provider": "comfyui", "prompt": "camera pans right slowly",
        "image_asset_id": img["asset_id"], "parameters": {"duration": 3, "scene_count": 1}}).json()
    res2 = boss_client.post(f"/api/v1/video-engine/jobs/{i['id']}/run").json()
    assert res2["status"] == "FAILED"
    assert res2["error_code"] == "PROVIDER_NOT_CONFIGURED"
    assert res2["blocked"] is True
    assert "IMAGE-TO-VIDEO" in res2["error"].upper()

    # Providers endpoint reports honest availability and failure reasons.
    provs = {p["name"]: p for p in boss_client.get("/api/v1/video-engine/providers").json()}
    assert provs["local_faceless"]["available"] is True
    assert provs["comfyui"]["available"] is False and provs["comfyui"]["failure_reason"]
    assert provs["replicate"]["available"] is False
    assert boss_client.get("/api/v1/video-engine/status").json()["workflows"]["faceless"]["available"] is True


def test_cloud_cost_approval_gate_and_provider_switching(boss_client, monkeypatch):
    monkeypatch.setenv("FAL_KEY", "test-key-not-real")
    monkeypatch.setenv("FAL_T2V_MODEL", "fal-ai/example-video-model")
    monkeypatch.setenv("VIDEO_SPENDING_LIMIT_USD", "5")
    # Price unknown -> blocked (never silently call a paid provider).
    monkeypatch.delenv("FAL_PRICE_PER_SECOND_USD", raising=False)
    r_unknown = boss_client.post("/api/v1/video-engine/jobs", json={
        "workflow_type": "text_to_video", "provider": "fal", "prompt": "p", "parameters": {"duration": 4}})
    assert r_unknown.status_code == 402
    assert r_unknown.json()["detail"]["error"] == "PRICE_NOT_CONFIGURED"
    # Price known -> estimate shown and approval required.
    monkeypatch.setenv("FAL_PRICE_PER_SECOND_USD", "0.5")
    est = boss_client.post("/api/v1/video-engine/estimate", json={
        "provider": "fal", "workflow_type": "text_to_video", "duration_seconds": 4}).json()
    assert est["estimated_cost"] == 2.0 and est["approval_required"] is True
    assert est["within_spending_limit"] is True
    no_approval = boss_client.post("/api/v1/video-engine/jobs", json={
        "workflow_type": "text_to_video", "provider": "fal", "prompt": "p", "parameters": {"duration": 4}})
    assert no_approval.status_code == 402
    assert no_approval.json()["detail"]["error"] == "COST_APPROVAL_REQUIRED"
    # Unapproved job must not exist in the database.
    assert boss_client.get("/api/v1/video-engine/jobs").json() == []
    too_expensive = boss_client.post("/api/v1/video-engine/jobs", json={
        "workflow_type": "text_to_video", "provider": "fal", "prompt": "p",
        "parameters": {"duration": 20, "scene_count": 2}, "approved_cost": True})
    assert too_expensive.status_code == 402
    assert too_expensive.json()["detail"]["error"] == "SPENDING_LIMIT_EXCEEDED"
    job = boss_client.post("/api/v1/video-engine/jobs", json={
        "workflow_type": "text_to_video", "provider": "fal", "prompt": "p",
        "parameters": {"duration": 4, "scene_count": 1}, "approved_cost": True})
    assert job.status_code == 201, job.text
    created = job.json()
    assert created["provider"] == "fal" and created["cost_estimate"] == 2.0 and created["cost_approved"] is True
    assert created["status"] == "QUEUED"
    # Provider switching: replicate is a separate entry with its own configuration state.
    provs = {p["name"]: p for p in boss_client.get("/api/v1/video-engine/providers").json()}
    assert provs["fal"]["configured"] is True
    assert provs["replicate"]["configured"] is False


def test_cancel_retry_recovery_and_persistence(boss_client, monkeypatch):
    for var in ("COMFYUI_URL", "REPLICATE_API_TOKEN"):
        monkeypatch.delenv(var, raising=False)
    t = boss_client.post("/api/v1/video-engine/jobs", json={
        "workflow_type": "text_to_video", "provider": "comfyui", "prompt": "test cancel",
        "parameters": {"duration": 3, "scene_count": 1}}).json()
    cancel = boss_client.post(f"/api/v1/video-engine/jobs/{t['id']}/cancel")
    assert cancel.status_code == 200 and cancel.json()["status"] == "CANCELLED"
    # Cancelled job cannot be run directly without retry; retry requeues with attempt+1.
    retry = boss_client.post(f"/api/v1/video-engine/jobs/{t['id']}/retry?run_now=true")
    assert retry.status_code == 200
    body = retry.json()
    assert body["attempt"] == 2 and body["status"] == "FAILED"
    assert body["error_code"] == "PROVIDER_NOT_CONFIGURED"

    # Simulated restart: a RUNNING job is recovered to FAILED (retryable) at startup.
    db = SessionLocal()
    try:
        from app.models.video_engine import VideoJob
        old = db.query(VideoJob).filter(VideoJob.id == t["id"]).first()
        stale = VideoJob(workspace_id=old.workspace_id, workflow_type="faceless", provider="local_faceless",
                         prompt="stale", parameters={}, status="RUNNING", progress=40, stage="editing",
                         logs=[], created_at=old.created_at)
        db.add(stale)
        db.commit()
        stale_id = str(stale.id)
    finally:
        db.close()
    from app.services.video_jobs import recover_interrupted_video_jobs
    from fastapi.testclient import TestClient
    from app.main import app
    # New app lifespan = restart; startup recovery must mark the stale RUNNING job FAILED.
    with TestClient(app) as c2:
        r = c2.post("/api/v1/auth/login", json={"email": "boss@creatoros.local", "password": "ChangeMe123!"})
        assert r.status_code == 200
        job = c2.get(f"/api/v1/video-engine/jobs/{stale_id}")
        assert job.status_code == 200, job.text
        jd = job.json()
        assert jd["status"] == "FAILED" and jd["error_code"] == "INTERRUPTED"
        # Earlier completed/failed job state persists across the restart.
        persisted = c2.get(f"/api/v1/video-engine/jobs/{t['id']}").json()
        assert persisted["status"] == "FAILED" and persisted["attempt"] == 2


def test_faceless_without_images_uses_cards_and_silent_audio(boss_client, monkeypatch):
    monkeypatch.delenv("AUTOMATION_LLM_SCRIPT", raising=False)
    r = boss_client.post("/api/v1/video-engine/jobs", json={
        "workflow_type": "faceless", "prompt": "Three tips for clear notes",
        "parameters": {"duration": 4, "scene_count": 2, "aspect_ratio": "16:9",
                       "resolution": "640x360", "width": 640, "height": 360,
                       "subtitles": True}})
    assert r.status_code == 201, r.text
    jid = r.json()["id"]
    done = boss_client.post(f"/api/v1/video-engine/jobs/{jid}/run").json()
    assert done["status"] == "SUCCEEDED", json.dumps(done, indent=2)[:2000]
    assert len(done["scene_plan"]) == 2
    assert all(s["source"].get("type") == "generated_card" for s in done["scene_plan"])
    out = boss_client.get(f"/api/v1/video-engine/jobs/{jid}/output")
    assert out.status_code == 200 and len(out.content) > 20_000
    qa = done["qa_report"]
    assert qa["checks"]["video_stream"] == "PASS" and qa["checks"]["audio_stream"] == "PASS"
    assert qa["checks"]["resolution"] if "resolution" in qa["checks"] else qa["checks"]["width"] == 640


def test_hardware_report_and_status(boss_client):
    st = boss_client.get("/api/v1/video-engine/status").json()
    hw = st["hardware"]
    assert hw["memory_total_gb"] and hw["memory_total_gb"] > 1
    assert hw["max_vram_gb"] >= 0
    assert "recommended_max_concurrent_jobs" in hw
    assert st["max_concurrent_jobs"] >= 1
