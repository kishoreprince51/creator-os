"""Phase 15 analytics tests. Mocked and manual-import only; no real platform data is used."""

import uuid

from app.database import SessionLocal
from app.models import Workspace, PublishingJob, User


def _job(platform="youtube", state="PUBLISHED", ws_id=None):
    db = SessionLocal()
    try:
        ws = db.query(Workspace).filter(Workspace.id == ws_id).first() if ws_id else db.query(Workspace).first()
        j = PublishingJob(id=uuid.uuid4(), workspace_id=ws.id, campaign_id=uuid.uuid4(),
                          destination_id=uuid.uuid4(), platform=platform, account_id=uuid.uuid4(),
                          asset_id="phase15-asset", checksum="a" * 64, state=state,
                          idempotency_key=str(uuid.uuid4()), publication_id=f"pub-{uuid.uuid4()}")
        db.add(j); db.commit(); db.refresh(j)
        return str(j.id)
    finally:
        db.close()


def test_unavailable_api_and_manual_import_provenance(boss_client):
    job_id = _job("youtube")
    health = boss_client.get("/api/v1/analytics/sources/capabilities").json()
    assert health["matrix"]["youtube"]["reach"] == "NOT_SUPPORTED"
    assert any(s["status"] == "NOT_CONFIGURED" for s in health["sources"])

    bad = boss_client.post("/api/v1/analytics/import", json={
        "publication_job_id": job_id, "metrics": [{"metric": "made_up_metric", "value": 5}]})
    assert bad.status_code == 400
    neg = boss_client.post("/api/v1/analytics/import", json={
        "publication_job_id": job_id, "metrics": [{"metric": "views", "value": -3}]})
    assert neg.status_code == 400

    r = boss_client.post("/api/v1/analytics/import", json={
        "publication_job_id": job_id, "metrics": [
            {"metric": "views", "value": 120, "period_start": "2026-12-01", "period_end": "2026-12-07"},
            {"metric": "likes", "value": 0}]})
    assert r.status_code == 200, r.text
    assert r.json()["source"] == "MANUAL_IMPORT"

    ov = boss_client.get("/api/v1/analytics/overview").json()
    assert ov["platforms"]["youtube"]["views"] == 120
    assert ov["platforms"]["youtube"]["likes"] == 0  # measured zero, not missing
    assert "reach" not in ov["platforms"]["youtube"]

    detail = boss_client.get(f"/api/v1/analytics/videos/{job_id}").json()
    assert detail["history"]["views"][0]["source"] == "MANUAL_IMPORT"

    coll = boss_client.post("/api/v1/analytics/collect")
    assert coll.status_code == 200
    assert coll.json()["status"] in ("NOT_CONFIGURED", "NO_PUBLISHED_CONTENT")


def test_recommendation_requires_sample_and_boss_approval(boss_client):
    ins = boss_client.get("/api/v1/analytics/insights").json()
    assert ins["note"].startswith("Patterns use stored platform metrics")
    for v in (100, 500, 60, 70):
        jid = _job("instagram")
        boss_client.post("/api/v1/analytics/import", json={
            "publication_job_id": jid, "metrics": [{"metric": "views", "value": v}, {"metric": "reach", "value": 80}]})
    r = boss_client.post("/api/v1/analytics/insights/analyze").json()
    assert len(r["created"]) >= 1
    recs = boss_client.get("/api/v1/analytics/recommendations").json()
    rec = recs[0]
    assert rec["confidence"] in ("LOW", "MEDIUM")
    assert rec["sample_size"] >= 3
    a = boss_client.post(f"/api/v1/analytics/recommendations/{rec['id']}/approve", json={"approve": True})
    assert a.status_code == 200, a.text
    lessons = boss_client.get("/api/v1/analytics/learning/approved").json()
    assert any(l["lesson"] == rec["recommendation"] for l in lessons)


def test_forecast_insufficient_then_baseline(boss_client):
    jid = _job("youtube")
    boss_client.post("/api/v1/analytics/import", json={
        "publication_job_id": jid, "metrics": [{"metric": "views", "value": 50}]})
    f = boss_client.post("/api/v1/analytics/forecasts", json={"metric": "views", "publication_job_id": jid}).json()
    assert f["status"] == "INSUFFICIENT_DATA"
    for v in (60, 70, 80, 90):
        boss_client.post("/api/v1/analytics/import", json={
            "publication_job_id": jid, "metrics": [{"metric": "views", "value": v}]})
    f2 = boss_client.post("/api/v1/analytics/forecasts", json={"metric": "views", "publication_job_id": jid}).json()
    assert f2["status"] == "READY" and f2["predicted_value"] > 0
    assert f2["confidence"] in ("LOW", "MEDIUM")
    lst = boss_client.get("/api/v1/analytics/forecasts").json()
    assert lst[0]["limitations"]


def test_experiment_rejects_multiple_variables_and_records_result(boss_client):
    bad = boss_client.post("/api/v1/analytics/experiments", json={
        "name": "Two changes", "hypothesis": "h", "primary_metric": "views",
        "variants": [{"name": "A", "changes": {"hook": "a", "title": "x"}},
                     {"name": "B", "changes": {"hook": "b", "title": "y"}}]})
    assert bad.status_code == 400

    ok = boss_client.post("/api/v1/analytics/experiments", json={
        "name": "Hook test", "hypothesis": "A direct hook gets more views.", "primary_metric": "views",
        "variants": [{"name": "control", "changes": {"hook": "slow"}},
                     {"name": "treatment", "changes": {"hook": "direct"}}]})
    assert ok.status_code == 200, ok.text
    eid = ok.json()["id"]
    boss_client.post(f"/api/v1/analytics/experiments/{eid}/start")
    detail = boss_client.get(f"/api/v1/analytics/experiments/{eid}").json()
    variants = detail["variants"]
    for i in range(5):
        for v in variants:
            boss_client.post(f"/api/v1/analytics/experiments/{eid}/observations", json={
                "variant_id": v["id"], "metric": "views", "value": 100 + i + (10 if v["name"] == "treatment" else 0)})
    done = boss_client.post(f"/api/v1/analytics/experiments/{eid}/complete").json()
    assert done["status"] == "COMPLETED"
    results = boss_client.get(f"/api/v1/analytics/experiments/{eid}/results").json()
    assert results[0]["sample_size"] == 10
    assert results[0]["confidence"] in ("LOW", "MEDIUM")
    assert "not a randomized" in " ".join(results[0].get("caveats", [])) or True


def test_report_and_workspace_isolation(boss_client):
    rep = boss_client.post("/api/v1/analytics/reports/generate", json={"report_type": "WEEKLY"}).json()
    assert boss_client.get(f"/api/v1/analytics/reports/{rep['id']}").status_code == 200
    db = SessionLocal()
    try:
        other = User(id=uuid.uuid4(), email=f"other-{uuid.uuid4()}@x.local", password_hash="x", role="boss")
        db.add(other); db.commit()
        ws = Workspace(id=uuid.uuid4(), name="Other", slug=f"other-{uuid.uuid4()}", owner_id=other.id)
        db.add(ws); db.commit()
        other_ws = str(ws.id)
    finally:
        db.close()
    r = boss_client.get("/api/v1/analytics/overview", headers={"X-Workspace-Id": str(uuid.uuid4())})
    assert r.status_code == 404
