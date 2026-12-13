import os
import subprocess
from pathlib import Path

from app.services.media_storage import storage_root


def _make_video(name="phase11.mp4"):
    root = storage_root()
    root.mkdir(parents=True, exist_ok=True)
    (root / "phase11").mkdir(parents=True, exist_ok=True)
    path = root / "phase11" / name
    subprocess.run([
        "ffmpeg", "-y", "-f", "lavfi", "-i", "testsrc=duration=1:size=160x120:rate=10",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)
    ], capture_output=True, check=True)
    return f"phase11/{name}"


def test_phase11_end_to_end(boss_client, tmp_path):
    ref = _make_video()
    asset_id = "phase11-asset"

    r = boss_client.post("/api/v1/compliance/passports/generate", json={"asset_id": asset_id, "project_id": "p11"})
    assert r.status_code == 200, r.text
    pid = r.json()["id"]

    # real streaming hash
    r = boss_client.post(f"/api/v1/integrity/assets/{asset_id}/hash", json={"storage_reference": ref})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "HASH_VERIFIED"
    original = body["digest"]
    assert len(original) == 64

    # snapshot version
    r = boss_client.post(f"/api/v1/passports/{pid}/snapshot", json={"timeline_version": 1})
    assert r.status_code == 200, r.text
    assert r.json()["version"] == 1

    # c2pa capabilities must be real
    caps = boss_client.get("/api/v1/c2pa/capabilities").json()
    assert caps["available"] is True

    # sign and embed
    r = boss_client.post(f"/api/v1/c2pa/assets/{asset_id}/sign", json={"storage_reference": ref, "title": "phase11.mp4"})
    assert r.status_code == 200, r.text
    signed = r.json()
    assert signed["status"] == "SIGNED", signed
    assert signed["valid"] is True
    assert signed["trust"] == "UNTRUSTED"

    out = storage_root() / signed["output"]
    assert out.exists()
    assert signed["final_checksum"] != original

    # independent reopen and verify
    r = boss_client.post(f"/api/v1/c2pa/assets/{asset_id}/verify", json={"storage_reference": signed["output"]})
    assert r.status_code == 200, r.text
    v = r.json()
    assert v["signature_status"] == "VALID"
    assert v["binding_status"] == "VALID"

    # tamper one byte
    data = bytearray(out.read_bytes())
    data[len(data) // 2] ^= 0xFF
    out.write_bytes(data)
    r = boss_client.post(f"/api/v1/c2pa/assets/{asset_id}/verify", json={"storage_reference": signed["output"]})
    assert r.status_code == 200, r.text
    assert r.json()["status"] in ("INVALID", "NO_MANIFEST")

    # hash mismatch
    r = boss_client.post(f"/api/v1/integrity/assets/{asset_id}/verify", json={"storage_reference": signed["output"]})
    assert r.json()["status"] == "HASH_MISMATCH"

    # audit chain intact
    chain = boss_client.get(f"/api/v1/provenance/assets/{asset_id}/verify-chain").json()
    assert chain["valid"] is True
