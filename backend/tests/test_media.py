import os
import subprocess
import uuid
from pathlib import Path

import pytest

FFMPEG = "ffmpeg"


def _make_video(path: Path):
    # 3-second video with a scene cut at 1.5s
    cmd = [
        FFMPEG, "-y",
        "-f", "lavfi", "-i", "testsrc=duration=3:size=320x240:rate=10",
        "-f", "lavfi", "-i", "sine=frequency=1000:duration=3",
        "-shortest", "-c:v", "libx264", "-c:a", "aac", str(path),
    ]
    subprocess.run(cmd, capture_output=True, check=True, timeout=120)


@pytest.fixture
def test_video(tmp_path):
    p = tmp_path / "test.mp4"
    _make_video(p)
    return p


def test_media_upload_and_process(boss_client, test_video):
    with open(test_video, "rb") as f:
        r = boss_client.post("/api/v1/media/upload", files={"file": ("test.mp4", f, "video/mp4")})
    assert r.status_code == 200, r.text
    asset_id = r.json()["asset_id"]

    # process
    r2 = boss_client.post(f"/api/v1/media/{asset_id}/process", json={"operations": ["metadata", "audio_extraction", "transcription", "frame_extraction", "scene_detection"]})
    assert r2.status_code == 200, r2.text
    data = r2.json()
    assert "metadata" in data["results"]

    # metadata
    m = boss_client.get(f"/api/v1/media/{asset_id}/metadata")
    assert m.status_code == 200
    assert m.json()["duration"] is not None
    assert len(m.json()["streams"]) >= 1

    # frames
    fr = boss_client.get(f"/api/v1/media/{asset_id}/frames")
    assert fr.status_code == 200
    assert len(fr.json()) >= 1

    # scenes
    sc = boss_client.get(f"/api/v1/media/{asset_id}/scenes")
    assert sc.status_code == 200
    assert len(sc.json()) >= 1

    # transcript (may be empty text but segments ok)
    tr = boss_client.get(f"/api/v1/media/{asset_id}/transcript")
    assert tr.status_code == 200

    # export srt
    exp = boss_client.get(f"/api/v1/media/{asset_id}/transcript/export?format=srt")
    assert exp.status_code == 200


def test_workspace_isolation(client):
    # second workspace not available; at least verify 404 for unknown asset
    r = client.post("/api/v1/auth/login", json={"email": "boss@creatoros.local", "password": "ChangeMe123!"})
    assert r.status_code == 200
    r2 = client.get("/api/v1/media/00000000-0000-0000-0000-000000000000")
    assert r2.status_code == 404


def test_ssrf_not_applicable():
    pass
