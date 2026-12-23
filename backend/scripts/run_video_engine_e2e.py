"""Run a real end-to-end video engine verification and save evidence files.

Usage (from backend/): python scripts/run_video_engine_e2e.py
Writes docs/samples/* and docs/VIDEO_ENGINE_EVIDENCE.json using the real API and FFmpeg.
Requires FFmpeg on PATH. Does not call any paid provider.
"""
import io
import json
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

from app.main import app  # noqa: E402
from app.services.media_storage import storage_root  # noqa: E402

SAMPLES = ROOT / "docs" / "samples"
SAMPLES.mkdir(parents=True, exist_ok=True)


def png(color, size=(1280, 720)):
    b = io.BytesIO()
    Image.new("RGB", size, color).save(b, format="PNG")
    return b.getvalue()


def wav(path: Path, seconds, freq):
    r = subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"sine=frequency={freq}:duration={seconds}",
                        "-ar", "44100", "-ac", "2", str(path)], capture_output=True)
    assert r.returncode == 0, r.stderr.decode()[:500]
    return path.read_bytes()


def main():
    ev = {"generated_at": datetime.now(timezone.utc).isoformat(), "workflows": {}}
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        with TestClient(app) as c:
            r = c.post("/api/v1/auth/login", json={"email": "boss@creatoros.local", "password": "ChangeMe123!"})
            assert r.status_code == 200, r.text
            ev["status"] = c.get("/api/v1/video-engine/status").json()
            ev["providers"] = c.get("/api/v1/video-engine/providers").json()

            def upload(kind, name, data, mime):
                r = c.post("/api/v1/video-engine/assets/upload", data={"kind": kind},
                           files={"file": (name, data, mime)})
                assert r.status_code == 201, r.text
                return r.json()

            a1 = upload("image", "scene1.png", png((25, 70, 140)), "image/png")
            a2 = upload("image", "scene2.png", png((150, 60, 35)), "image/png")
            vo = upload("audio", "voiceover.wav", wav(td / "vo.wav", 5.0, 330), "audio/wav")
            mu = upload("audio", "music.wav", wav(td / "mu.wav", 2.5, 220), "audio/wav")
            ev["test_assets"] = {"image1": a1, "image2": a2, "voiceover": vo, "music": mu}

            script = ("Small teams do not need a studio to publish every week. "
                      "Start with one clear idea and one simple outline. "
                      "Record a short voiceover, add captions, and render with FFmpeg.")
            job = c.post("/api/v1/video-engine/jobs", json={
                "workflow_type": "faceless", "provider": "local_faceless", "prompt": script,
                "input_assets": [
                    {"role": "image", "asset_id": a1["asset_id"]},
                    {"role": "image", "asset_id": a2["asset_id"]},
                    {"role": "voiceover", "asset_id": vo["asset_id"]},
                    {"role": "music", "asset_id": mu["asset_id"]},
                ],
                "parameters": {"script": script, "scene_images": [a1["asset_id"], a2["asset_id"]],
                               "aspect_ratio": "16:9", "resolution": "1280x720", "width": 1280, "height": 720,
                               "duration": 8, "scene_count": 2, "transition": "fade", "subtitles": True},
            }).json()
            done = c.post(f"/api/v1/video-engine/jobs/{job['id']}/run").json()
            out = c.get(f"/api/v1/video-engine/jobs/{job['id']}/output")
            thumb = c.get(f"/api/v1/video-engine/jobs/{job['id']}/thumbnail")
            sample_mp4 = SAMPLES / "faceless_sample.mp4"
            sample_thumb = SAMPLES / "faceless_sample_thumbnail.jpg"
            if out.status_code == 200:
                sample_mp4.write_bytes(out.content)
            if thumb.status_code == 200:
                sample_thumb.write_bytes(thumb.content)
            # Independent ffprobe of the copied sample.
            probe = None
            if sample_mp4.exists():
                pr = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json",
                                     "-show_format", "-show_streams", str(sample_mp4)],
                                    capture_output=True, text=True)
                probe = json.loads(pr.stdout or "{}")
            ap = c.post(f"/api/v1/video-engine/jobs/{job['id']}/approval",
                        json={"action": "approve", "kind": "final"}).json()
            ev["workflows"]["faceless"] = {
                "status": "PASS" if done.get("status") == "SUCCEEDED" and out.status_code == 200 else "FAIL",
                "job_id": job["id"], "run_result": done,
                "output_download": {"http_status": out.status_code, "bytes": len(out.content),
                                    "content_type": out.headers.get("content-type")},
                "thumbnail_download": {"http_status": thumb.status_code, "bytes": len(thumb.content)},
                "sample_files": [str(sample_mp4.relative_to(ROOT)), str(sample_thumb.relative_to(ROOT))],
                "independent_ffprobe": {"format": (probe or {}).get("format"),
                                        "streams": [{k: s.get(k) for k in ("codec_type", "codec_name", "width", "height", "r_frame_rate", "duration", "sample_rate", "channels")} for s in (probe or {}).get("streams", [])]},
                "approval_after_approve": ap.get("approval_status"),
                "subtitle_segments": len(done.get("parameters", {}).get("scene_texts", [])),
            }

            # Text-to-video with no configured provider -> honest BLOCKED.
            t = c.post("/api/v1/video-engine/jobs", json={
                "workflow_type": "text_to_video", "provider": "comfyui",
                "prompt": "A calm ocean at sunrise, slow drone shot",
                "parameters": {"duration": 4, "scene_count": 1}}).json()
            tr = c.post(f"/api/v1/video-engine/jobs/{t['id']}/run").json()
            ev["workflows"]["text_to_video"] = {
                "status": "BLOCKED" if tr.get("status") == "FAILED" and tr.get("error_code") == "PROVIDER_NOT_CONFIGURED" else "FAIL",
                "job_id": t["id"], "provider": "comfyui", "run_result": tr,
                "reason": "No local ComfyUI server/workflow or cloud provider (Replicate/fal) credentials configured; local GTX 1050 3 GB VRAM cannot run modern text-to-video models."}

            # Image-to-video with real image but no configured provider -> honest BLOCKED.
            i = c.post("/api/v1/video-engine/jobs", json={
                "workflow_type": "image_to_video", "provider": "comfyui",
                "prompt": "Slow camera push in", "image_asset_id": a1["asset_id"],
                "parameters": {"duration": 4, "scene_count": 1, "width": 1280, "height": 720}}).json()
            ir = c.post(f"/api/v1/video-engine/jobs/{i['id']}/run").json()
            ev["workflows"]["image_to_video"] = {
                "status": "BLOCKED" if ir.get("status") == "FAILED" and ir.get("error_code") == "PROVIDER_NOT_CONFIGURED" else "FAIL",
                "job_id": i["id"], "provider": "comfyui", "run_result": ir,
                "reason": "No local ComfyUI server/workflow or cloud provider credentials configured; no animation was fabricated."}

    (ROOT / "docs" / "VIDEO_ENGINE_EVIDENCE.json").write_text(json.dumps(ev, indent=2), encoding="utf-8")
    print(json.dumps({k: {"status": v["status"]} for k, v in ev["workflows"].items()}, indent=2))
    print("faceless qa:", json.dumps(ev["workflows"]["faceless"]["run_result"].get("qa_report", {}).get("checks"), indent=2)[:1500])
    print("sample exists:", (SAMPLES / "faceless_sample.mp4").exists(), (SAMPLES / "faceless_sample.mp4").stat().st_size if (SAMPLES / "faceless_sample.mp4").exists() else 0)


if __name__ == "__main__":
    main()
