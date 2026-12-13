import subprocess
from pathlib import Path

import pytest

FFMPEG = "ffmpeg"


def _make_video(path: Path):
    cmd = [FFMPEG, "-y", "-f", "lavfi", "-i", "testsrc=duration=2:size=320x240:rate=10",
           "-f", "lavfi", "-i", "sine=frequency=440:duration=2", "-shortest",
           "-c:v", "libx264", "-c:a", "aac", str(path)]
    subprocess.run(cmd, capture_output=True, check=True, timeout=120)


@pytest.fixture
def test_video(tmp_path):
    p = tmp_path / "t.mp4"
    _make_video(p)
    return p


def test_editor_project_timeline_render(boss_client, test_video):
    # upload media
    with open(test_video, "rb") as f:
        r = boss_client.post("/api/v1/media/upload", files={"file": ("t.mp4", f, "video/mp4")})
    assert r.status_code == 200
    asset_id = r.json()["asset_id"]

    # create editing project
    r2 = boss_client.post("/api/v1/editor/projects", json={"name": "Edit"})
    assert r2.status_code == 200
    pid = r2.json()["id"]
    tid = r2.json()["timeline_id"]

    # add track
    tr = boss_client.post(f"/api/v1/editor/timelines/{tid}/tracks", json={"track_type": "video", "name": "V1"})
    assert tr.status_code == 200
    track_id = tr.json()["id"]

    # add clip
    cl = boss_client.post(f"/api/v1/editor/tracks/{track_id}/clips", json={"track_id": track_id, "asset_id": asset_id, "timeline_start": 0, "duration": 2})
    assert cl.status_code == 200

    # presets
    pr = boss_client.get("/api/v1/editor/presets")
    assert pr.status_code == 200

    # render
    r3 = boss_client.post(f"/api/v1/editor/timelines/{tid}/render", json={"timeline_id": tid, "preset": "landscape"})
    assert r3.status_code == 200
    job_id = r3.json()["job_id"]
    job = boss_client.get(f"/api/v1/editor/render-jobs/{job_id}")
    assert job.status_code == 200
    assert job.json()["status"] == "COMPLETED", job.json()
    assert len(job.json()["outputs"]) >= 1
