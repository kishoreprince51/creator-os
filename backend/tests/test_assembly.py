import subprocess
from pathlib import Path


def test_assembly_and_render(boss_client):
    # make a real test clip inside media storage
    root = Path("media_storage")
    root.mkdir(parents=True, exist_ok=True)
    clip = root / "test_assets" / "clip.mp4"
    clip.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "testsrc=duration=2:size=320x240:rate=10",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(clip)], capture_output=True, check=True, timeout=120)

    p = boss_client.post("/api/v1/production/projects", json={"project_id": "p10"})
    assert p.status_code == 200
    pid = p.json()["id"]
    plan = boss_client.post(f"/api/v1/production/projects/{pid}/plan", json={"scenes": [
        {"scene_number": 1, "narration": "Hello", "generation_prompt": "scene", "duration": 2}
    ]})
    assert plan.status_code == 200
    scenes = boss_client.get(f"/api/v1/production/projects/{pid}/scenes").json()
    sid = scenes[0]["id"]
    reg = boss_client.post(f"/api/v1/production/projects/{pid}/assets", json={
        "scene_id": sid, "asset_type": "video", "storage_reference": "test_assets/clip.mp4", "duration": 2, "status": "APPROVED"
    })
    assert reg.status_code == 200
    # assemble
    asm = boss_client.post(f"/api/v1/production/{pid}/assemble-timeline")
    assert asm.status_code == 200, asm.text
    assert asm.json()["status"] == "COMPLETED"
    tid = asm.json()["timeline_id"]
    # sync
    sync = boss_client.post(f"/api/v1/timeline/{tid}/synchronization-check")
    assert sync.status_code == 200
    # profiles
    prof = boss_client.get("/api/v1/export-profiles")
    assert prof.status_code == 200
    assert len(prof.json()) >= 1
    profile_id = prof.json()[0]["id"]
    # render
    rj = boss_client.post("/api/v1/render/jobs", json={"timeline_id": tid, "profile_id": profile_id})
    assert rj.status_code == 200, rj.text
    jid = rj.json()["job_id"]
    assert rj.json()["status"] == "COMPLETED", rj.json()
    job = boss_client.get(f"/api/v1/render/jobs/{jid}")
    assert job.status_code == 200
    assert job.json()["status"] == "COMPLETED"
    # QA
    qa = boss_client.post(f"/api/v1/render/{jid}/qa")
    assert qa.status_code == 200
    assert qa.json()["status"] in ("PASS", "PASS_WITH_WARNINGS")
    # delivery
    dp = boss_client.post(f"/api/v1/production/{pid}/delivery-package")
    assert dp.status_code == 200
    assert dp.json()["status"] in ("READY", "INCOMPLETE")
    # mappings
    mp = boss_client.get(f"/api/v1/production/{pid}/timeline-mappings")
    assert mp.status_code == 200
    # logs
    logs = boss_client.get(f"/api/v1/render/jobs/{jid}/logs")
    assert logs.status_code == 200
