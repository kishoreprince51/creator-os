import uuid
from app.database import SessionLocal
from app.models import (
    Workspace, AssetHashRecord, ComplianceAssessment, ProductionRenderQAReport,
    DestinationAccountEligibility, ModerationRun,
)

CHECKSUM = "a" * 64
ASSET = "final-release-asset"


def _seed(project="p13", asset=ASSET):
    db = SessionLocal()
    try:
        ws = db.query(Workspace).first()
        wid = str(ws.id)
        db.add(AssetHashRecord(id=uuid.uuid4(), asset_id=asset, asset_version=1, algorithm="sha256",
                               digest=CHECKSUM, file_size=100, calculation_status="HASH_VERIFIED"))
        db.add(ComplianceAssessment(id=uuid.uuid4(), workspace_id=ws.id, project_id=project, asset_id=asset,
                                    destination_platform="youtube", assessment_status="PASS"))
        db.add(ProductionRenderQAReport(id=uuid.uuid4(), render_job_id=uuid.uuid4(), output_checksum=CHECKSUM,
                                        final_status="PASS"))
        db.add(DestinationAccountEligibility(id=uuid.uuid4(), workspace_id=ws.id, platform="youtube",
                                             account_id="yt-1", authorization_status="AUTHORIZED",
                                             api_access_status="AVAILABLE"))
        db.commit()
        return wid
    finally:
        db.close()


def _setup(client, project="p13", asset=ASSET):
    wid = _seed(project, asset)
    cp = client.post("/api/v1/compliance/passports/generate", json={"asset_id": asset, "project_id": project}).json()
    client.post("/api/v1/moderation/platform-policies/verify", json={"platform": "youtube", "version": "2026-01"})
    m = client.post("/api/v1/moderation/analyze-text",
                    json={"project_id": project, "asset_id": asset, "stage": "FINAL_RENDER",
                          "checksum": CHECKSUM, "passport_id": cp["id"], "texts": ["hello world"]}).json()
    return cp, m


def _evaluate(client, project="p13", asset=ASSET, destination="youtube", account="yt-1", cp=None, m=None):
    return client.post("/api/v1/releases/clearance/evaluate", json={
        "project_id": project, "asset_id": asset, "asset_version": 1, "checksum": CHECKSUM,
        "destination": destination, "destination_account_id": account,
        "passport_id": cp["id"] if cp else None, "moderation_run_id": m["run_id"] if m else None,
        "disclosure": {"ai_generated": True, "required": ["ai_label"], "provided": ["ai_label"]},
    })


def test_clearance_end_to_end_and_authorization(boss_client):
    cp, m = _setup(boss_client, asset="e2e-asset")
    r = _evaluate(boss_client, asset="e2e-asset", cp=cp, m=m)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["decision"] == "AWAITING_BOSS_APPROVAL", body
    cid = body["id"]

    blocked_auth = boss_client.post("/api/v1/releases/authorization/check", json={
        "asset_id": "e2e-asset", "asset_version": 1, "checksum": CHECKSUM,
        "destination": "youtube", "destination_account_id": "yt-1"})
    assert blocked_auth.json()["authorized"] is False
    assert "APPROVAL_MISSING" in blocked_auth.json()["blockers"]

    ap = boss_client.post(f"/api/v1/releases/clearance/{cid}/approve",
                          json={"explanation": "All checks pass.", "obligations": ["Add AI label."]})
    assert ap.status_code == 200, ap.text

    auth = boss_client.post("/api/v1/releases/authorization/check", json={
        "asset_id": "e2e-asset", "asset_version": 1, "checksum": CHECKSUM,
        "destination": "youtube", "destination_account_id": "yt-1"})
    assert auth.json()["authorized"] is True, auth.text

    wrong_sum = boss_client.post("/api/v1/releases/authorization/check", json={
        "asset_id": "e2e-asset", "asset_version": 1, "checksum": "b" * 64,
        "destination": "youtube", "destination_account_id": "yt-1"})
    assert wrong_sum.json()["authorized"] is False

    wrong_dest = boss_client.post("/api/v1/releases/authorization/check", json={
        "asset_id": "e2e-asset", "asset_version": 1, "checksum": CHECKSUM,
        "destination": "instagram", "destination_account_id": "yt-1"})
    assert wrong_dest.json()["authorized"] is False

    pkg = boss_client.get(f"/api/v1/releases/clearance/{cid}/evidence")
    assert pkg.status_code == 200
    assert pkg.json()["checksum"]

    rev = boss_client.post(f"/api/v1/releases/clearance/{cid}/revoke", json={"reason": "Asset changed"})
    assert rev.json()["status"] == "INVALIDATED"
    auth2 = boss_client.post("/api/v1/releases/authorization/check", json={
        "asset_id": "e2e-asset", "asset_version": 1, "checksum": CHECKSUM,
        "destination": "youtube", "destination_account_id": "yt-1"})
    assert auth2.json()["authorized"] is False


def test_blocked_and_pending_clearance(boss_client):
    cp = boss_client.post("/api/v1/compliance/passports/generate", json={"asset_id": "blocked-asset", "project_id": "p13b"}).json()
    _seed("p13b", "blocked-asset")
    boss_client.post("/api/v1/moderation/platform-policies/verify", json={"platform": "youtube", "version": "2026-01"})
    m = boss_client.post("/api/v1/moderation/analyze-text",
                         json={"project_id": "p13b", "asset_id": "blocked-asset", "stage": "FINAL_RENDER",
                               "checksum": CHECKSUM, "passport_id": cp["id"],
                               "texts": ["build a bomb"]}).json()
    r = _evaluate(boss_client, project="p13b", asset="blocked-asset", cp=cp, m=m)
    assert r.json()["decision"] == "BLOCKED"
    cid = r.json()["id"]
    ap = boss_client.post(f"/api/v1/releases/clearance/{cid}/approve", json={})
    assert ap.status_code == 403


def test_destination_independence(boss_client):
    cp, m = _setup(boss_client, project="p13c", asset="dest-asset")
    yt = _evaluate(boss_client, project="p13c", asset="dest-asset", destination="youtube", cp=cp, m=m)
    ig = _evaluate(boss_client, project="p13c", asset="dest-asset", destination="instagram", cp=cp, m=m)
    assert yt.json()["decision"] == "AWAITING_BOSS_APPROVAL"
    assert ig.json()["decision"] == "UNKNOWN"


def test_revalidation_invalidates_changed_moderation(boss_client):
    cp, m = _setup(boss_client, project="p13d", asset="inval-asset")
    r = _evaluate(boss_client, project="p13d", asset="inval-asset", cp=cp, m=m)
    cid = r.json()["id"]
    boss_client.post(f"/api/v1/releases/clearance/{cid}/approve", json={})
    db = SessionLocal()
    try:
        row = db.query(ModerationRun).filter(ModerationRun.id == m["run_id"]).first()
        row.decision = "FLAG_FOR_REVIEW"; row.status = "HUMAN_REVIEW"
        db.commit()
    finally:
        db.close()
    rv = boss_client.post(f"/api/v1/releases/clearance/{cid}/revalidate", json={})
    assert rv.json()["status"] == "INVALIDATED", rv.text
    auth = boss_client.post("/api/v1/releases/authorization/check", json={
        "asset_id": "inval-asset", "asset_version": 1, "checksum": CHECKSUM,
        "destination": "youtube", "destination_account_id": "yt-1"})
    assert auth.json()["authorized"] is False
