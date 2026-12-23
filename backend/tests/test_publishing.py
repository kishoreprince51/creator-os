"""Mocked platform adapter tests. They do not prove a real platform upload."""

import hashlib
import json
import uuid

from app.database import SessionLocal
from app.models import (
    Workspace, AssetHashRecord, ComplianceAssessment, ProductionRenderQAReport,
    DestinationAccountEligibility, PlatformAccount, EncryptedPlatformCredential,
)
from app.services import publishing as pub
from app.services.media_storage import storage_root

REF = "phase14/approved.mp4"
ASSET = "publish-asset"


class FakeAdapter:
    platform = "youtube"

    def __init__(self, ok=True):
        self.ok = ok

    def upload(self, job, path, metadata):
        if not self.ok:
            return {"status": "FAILED", "error": "mock platform rejected upload"}
        return {"upload_id": "up-1", "platform_job_id": "plat-1", "status": "PUBLISHED",
                "publication_id": "published-1", "publication_url": "https://example.invalid/watch?v=mock",
                "visibility": "private", "verified": True}


def _media():
    root = storage_root(); (root / "phase14").mkdir(parents=True, exist_ok=True)
    data = b"creatoros-phase14-test-video" * 2000
    (root / REF).write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def _seed(checksum):
    db = SessionLocal()
    try:
        ws = db.query(Workspace).first()
        db.add(AssetHashRecord(id=uuid.uuid4(), asset_id=ASSET, asset_version=1, algorithm="sha256",
                               digest=checksum, file_size=1, calculation_status="HASH_VERIFIED"))
        db.add(ComplianceAssessment(id=uuid.uuid4(), workspace_id=ws.id, project_id="p14", asset_id=ASSET,
                                    assessment_status="PASS"))
        db.add(ProductionRenderQAReport(id=uuid.uuid4(), render_job_id=uuid.uuid4(), output_checksum=checksum,
                                        final_status="PASS"))
        for platform in ("youtube", "instagram"):
            db.add(DestinationAccountEligibility(id=uuid.uuid4(), workspace_id=ws.id, platform=platform,
                                                 account_id=f"{platform}-acct", authorization_status="AUTHORIZED",
                                                 api_access_status="AVAILABLE"))
            acct = PlatformAccount(id=uuid.uuid4(), workspace_id=ws.id, platform=platform,
                                    platform_account_id=f"{platform}-acct", display_name=platform,
                                    connection_status="CONNECTED", account_type="test",
                                    capability_status="TEST_ONLY")
            db.add(acct); db.commit()
            db.add(EncryptedPlatformCredential(id=uuid.uuid4(), account_id=acct.id,
                                                access_token_ciphertext=pub.encrypt_token("mock-token")))
        db.commit()
    finally:
        db.close()


def _approved_clearance(client, checksum):
    cp = client.post("/api/v1/compliance/passports/generate", json={"asset_id": ASSET, "project_id": "p14"}).json()
    client.post("/api/v1/moderation/platform-policies/verify", json={"platform": "youtube", "version": "2026-01"})
    m = client.post("/api/v1/moderation/analyze-text",
                    json={"project_id": "p14", "asset_id": ASSET, "stage": "FINAL_RENDER",
                          "checksum": checksum, "passport_id": cp["id"], "texts": ["hello world"]}).json()
    r = client.post("/api/v1/releases/clearance/evaluate", json={
        "project_id": "p14", "asset_id": ASSET, "asset_version": 1, "checksum": checksum,
        "destination": "youtube", "destination_account_id": "youtube-acct", "passport_id": cp["id"],
        "moderation_run_id": m["run_id"], "disclosure": {"ai_generated": False},
    }).json()
    assert r["decision"] == "AWAITING_BOSS_APPROVAL", r
    client.post(f"/api/v1/releases/clearance/{r['id']}/approve", json={"explanation": "ok"})
    return r["id"]


def _account_id():
    db = SessionLocal()
    try:
        return str(db.query(PlatformAccount).filter(PlatformAccount.platform == "youtube").first().id)
    finally:
        db.close()


def _campaign(client, checksum, clearance_id, account_id, platform="youtube"):
    r = client.post("/api/v1/publishing/campaigns", json={
        "project_id": "p14", "asset_id": ASSET, "asset_version": 1, "checksum": checksum,
        "storage_reference": REF, "clearance_id": clearance_id, "name": "Mock campaign",
        "destinations": [{"platform": platform, "account_id": account_id, "mode": "PUBLISH_NOW",
                          "metadata": {"title": "Test video", "description": "Hello"}}],
    })
    assert r.status_code == 200, r.text
    return r.json()


def test_mocked_youtube_publish_and_verify(boss_client, monkeypatch):
    assert boss_client.get("/api/v1/publishing/accounts").status_code == 200
    checksum = _media(); _seed(checksum)
    cid = _approved_clearance(boss_client, checksum)
    acct = _account_id()
    monkeypatch.setitem(pub.ADAPTERS, "youtube", FakeAdapter())
    camp = _campaign(boss_client, checksum, cid, acct)
    assert camp["status"] == "DRAFT"
    boss_client.post(f"/api/v1/publishing/campaigns/{camp['id']}/approve")
    sub = boss_client.post(f"/api/v1/publishing/campaigns/{camp['id']}/submit")
    assert sub.status_code == 200, sub.text
    job = sub.json()["jobs"][0]
    assert job["state"] == "PUBLISHED", job
    vr = boss_client.post(f"/api/v1/publishing/jobs/{job['id']}/verify")
    assert vr.status_code == 200, vr.text
    ver = vr.json()
    assert ver["status"] == "PUBLISHED" and ver["publication_id"] == "published-1", ver
    d = boss_client.get("/api/v1/publishing/dashboard").json()
    assert d["published"] >= 1


def test_mocked_failure_is_independent_and_checksum_blocks(boss_client, monkeypatch):
    checksum = _media(); _seed(checksum)
    cid = _approved_clearance(boss_client, checksum)
    db = SessionLocal()
    try:
        acct = str(db.query(PlatformAccount).filter(PlatformAccount.platform == "instagram").first().id)
    finally:
        db.close()
    monkeypatch.setitem(pub.ADAPTERS, "instagram", FakeAdapter(ok=False))
    camp = _campaign(boss_client, checksum, cid, acct, platform="instagram")
    boss_client.post(f"/api/v1/publishing/campaigns/{camp['id']}/approve")
    sub = boss_client.post(f"/api/v1/publishing/campaigns/{camp['id']}/submit")
    assert sub.json()["jobs"][0]["state"] == "BLOCKED"

    bad = boss_client.post("/api/v1/publishing/campaigns", json={
        "project_id": "p14", "asset_id": ASSET, "asset_version": 1, "checksum": "b" * 64,
        "storage_reference": REF, "clearance_id": cid,
        "destinations": [{"platform": "youtube", "account_id": _account_id(), "mode": "PUBLISH_NOW",
                          "metadata": {"title": "Bad"}}],
    }).json()
    boss_client.post(f"/api/v1/publishing/campaigns/{bad['id']}/approve")
    bad_sub = boss_client.post(f"/api/v1/publishing/campaigns/{bad['id']}/submit").json()
    assert bad_sub["jobs"][0]["state"] == "BLOCKED"


def test_oauth_not_configured(boss_client):
    r = boss_client.post("/api/v1/publishing/accounts/connect",
                         json={"platform": "youtube", "redirect_uri": "http://127.0.0.1:8000/cb"})
    assert r.status_code == 200
    assert r.json()["status"] == "NOT_CONFIGURED"
    caps = boss_client.get("/api/v1/publishing/platforms").json()
    assert all(c["real_upload_tested"] is False for c in caps)
