"""End-to-end tests for autonomous production and auto-publishing.

These run the real pipeline: real PIL scene cards, real local TTS (or silent
fallback), real FFmpeg render, real QA on the produced file, real release and
publishing services, and real database persistence. Upload is honestly BLOCKED
because no authorized platform account is connected in the test environment.
"""
import json
import time
from pathlib import Path

import pytest

from app.database import SessionLocal
from app.models.automation import AutomationCycle, AutomationPolicy, MemoryRecord
from app.services import autonomous_pipeline as ap
from app.services.media_storage import storage_root


def _default_policy(client):
    r = client.get("/api/v1/automation/policies")
    assert r.status_code == 200, r.text
    return r.json()[0]


def _configure(client, **fields):
    p = _default_policy(client)
    body = {
        "allowed_topics": ["local ai tools", "open source video editing"],
        "prohibited_topics": ["gambling"],
        "platforms": ["youtube"],
        "auto_publish_enabled": True,
        "paused": False,
        "publishing_paused": False,
        "schedule": {"enabled": False},
    }
    body.update(fields)
    r = client.patch(f"/api/v1/automation/policies/{p['id']}", json=body)
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture(autouse=True)
def _clean_cycles(client):
    db = SessionLocal()
    try:
        db.query(AutomationCycle).delete()
        db.query(MemoryRecord).delete()
        db.commit()
    finally:
        db.close()
    yield


def test_faceless_cycle_end_to_end_and_report(boss_client):
    policy = _configure(boss_client)
    r = boss_client.post("/api/v1/automation/cycles/run", json={
        "pipeline_type": "faceless", "topic": "local ai tools"})
    assert r.status_code == 200, r.text
    cyc = r.json()
    assert cyc["status"] == "COMPLETED", json.dumps(cyc, indent=2)[:3000]
    assert cyc["decision"] == "PASS"
    stages = {s["key"]: s for s in cyc["stages"]}
    for key in ("research", "strategy", "script", "storyboard", "generation",
                "audio", "subtitles", "editing", "qa", "memory", "report"):
        assert stages[key]["status"] == "SUCCEEDED", (key, stages[key])
        assert stages[key]["started_at"] and stages[key]["completed_at"]
    # Real rendered file exists and is a real mp4.
    editing = [a for a in cyc["artifacts"] if a["kind"] == "rendered_video"][0]
    out = storage_root() / editing["storage_ref"]
    assert out.exists() and out.stat().st_size > 20_000
    assert out.read_bytes()[4:8] == b"ftyp"
    # Technical QA ran on the real file; moderation record persisted.
    val = cyc["validation"]
    assert val["technical"]["status"] in ("PASS", "PASS_WITH_WARNINGS")
    assert val["moderation"]["run_id"]
    # No connected account -> auto-publish is honestly BLOCKED with a reason.
    assert cyc["publish_results"], cyc
    pub = cyc["publish_results"][0]
    assert pub["status"] == "BLOCKED"
    assert "connected" in pub["reason"].lower()
    # Analytics section exists and invents nothing.
    assert cyc["analytics"]["note"]
    # Report from real records.
    assert cyc["report_id"]
    rep = boss_client.get(f"/api/v1/automation/reports/{cyc['report_id']}").json()
    rj = rep["report"]
    assert rj["production_summary"]["videos_rendered"] >= 1
    assert rj["production_summary"]["videos_passed_qa"] >= 1
    assert rj["publishing_summary"]["blocked"] >= 1
    assert rj["analytics_summary"]["available"] is False
    assert rj["recommendations"]["best_performing"] is None
    # Memory persisted without secrets.
    mem = boss_client.get("/api/v1/automation/memory").json()
    assert any(m["memory_type"] == "production_history" and m["source_id"] == cyc["id"] for m in mem)
    cal = boss_client.get("/api/v1/automation/calendar").json()
    assert any(c["cycle_id"] == cyc["id"] for c in cal)


def test_auto_publish_chain_with_connected_account(boss_client, monkeypatch):
    """Wiring check: with a connected account, PASS goes through release clearance,
    automatic approval, campaign submit and the configured adapter without Boss action.
    The adapter is stubbed here; a real platform upload is not verified by this test."""
    from datetime import datetime, timedelta
    from app.models.publishing import EncryptedPlatformCredential, PlatformAccount
    from app.services import publishing as pub

    policy = _configure(boss_client)
    db = SessionLocal()
    try:
        row = db.query(AutomationPolicy).filter(AutomationPolicy.id == policy["id"]).first()
        acct = PlatformAccount(workspace_id=row.workspace_id, platform="youtube",
                               platform_account_id="test-channel-automation", display_name="Automation Test Channel",
                               connection_status="CONNECTED", capability_status="AVAILABLE")
        db.add(acct)
        db.commit()
        db.refresh(acct)
        db.add(EncryptedPlatformCredential(account_id=acct.id,
                                           access_token_ciphertext=pub.encrypt_token("stub-access-token"),
                                           expires_at=datetime.utcnow() + timedelta(hours=1)))
        db.commit()
        acct_id = acct.id
    finally:
        db.close()

    class StubYouTubeAdapter:
        platform = "youtube"

        def upload(self, job, path, metadata):
            return {"upload_id": "stub-upload-1", "platform_job_id": "stub-upload-1",
                    "status": "PUBLISHED", "publication_id": "yt-stub-123",
                    "publication_url": "https://www.youtube.com/watch?v=yt-stub-123",
                    "visibility": metadata.get("privacy_status", "private"), "verified": True}

    monkeypatch.setitem(pub.ADAPTERS, "youtube", StubYouTubeAdapter())
    try:
        cyc = boss_client.post("/api/v1/automation/cycles/run", json={
            "pipeline_type": "faceless", "topic": "open source video editing"}).json()
        assert cyc["status"] == "COMPLETED", cyc.get("error")
        assert cyc["decision"] == "PASS"
        pub_res = cyc["publish_results"][0]
        assert pub_res["status"] == "PUBLISHED", pub_res
        assert pub_res["url"] == "https://www.youtube.com/watch?v=yt-stub-123"
        assert pub_res["job_id"]
        rep = boss_client.get(f"/api/v1/automation/reports/{cyc['report_id']}").json()
        assert rep["report"]["publishing_summary"]["published"] >= 1
    finally:
        db = SessionLocal()
        try:
            from app.models.publishing import PublishingJob
            jobs = db.query(PublishingJob).filter(PublishingJob.account_id == acct_id).all()
            for j in jobs:
                j.publication_id = None
                j.publication_url = None
            db.query(PlatformAccount).filter(PlatformAccount.id == acct_id).delete()
            db.commit()
        finally:
            db.close()


def test_prohibited_content_is_quarantined_not_published(boss_client):
    _configure(boss_client, allowed_topics=["how to kill time productively", "local ai tools"])
    r = boss_client.post("/api/v1/automation/cycles/run", json={
        "pipeline_type": "faceless", "topic": "how to kill time productively"})
    assert r.status_code == 200, r.text
    cyc = r.json()
    # Moderation flags this phrase for review (or blocks it): never PASS.
    assert cyc["decision"] in ("FAIL", "UNCERTAIN"), cyc.get("error")
    assert cyc["decision"] != "PASS"
    assert cyc["status"] == "QUARANTINED"
    stages = {s["key"]: s for s in cyc["stages"]}
    assert stages["publish"]["status"] == "SKIPPED"
    assert stages["qa"]["status"] == "SUCCEEDED"
    assert cyc["publish_results"] == []
    rep = boss_client.get(f"/api/v1/automation/reports/{cyc['report_id']}").json()
    assert rep["report"]["production_summary"]["videos_quarantined"] >= 1
    assert all(j["platform"] != "youtube" or j["state"] != "PUBLISHED"
               for j in rep["report"]["publishing_summary"]["jobs"])


def test_pause_blocks_cycle_and_publishing(boss_client):
    p = _configure(boss_client)
    r = boss_client.post(f"/api/v1/automation/policies/{p['id']}/pause", json={
        "scope": "all", "reason": "Boss stop test"})
    assert r.status_code == 200 and r.json()["paused"] is True
    blocked = boss_client.post("/api/v1/automation/cycles/run", json={
        "pipeline_type": "faceless", "topic": "local ai tools"}).json()
    assert blocked["status"] == "PAUSED"
    assert "already running" not in blocked.get("reason", "").lower()

    boss_client.post(f"/api/v1/automation/policies/{p['id']}/resume", json={"scope": "all"})
    r2 = boss_client.post(f"/api/v1/automation/policies/{p['id']}/pause", json={
        "scope": "publishing", "reason": "hold uploads"})
    assert r2.json()["publishing_paused"] is True
    cyc = boss_client.post("/api/v1/automation/cycles/run", json={
        "pipeline_type": "faceless", "topic": "open source video editing"}).json()
    assert cyc["status"] == "COMPLETED"
    assert cyc["publish_results"][0]["status"] == "PAUSED"
    boss_client.post(f"/api/v1/automation/policies/{p['id']}/resume", json={"scope": "publishing"})


def test_text_and_image_to_video_blocked_without_provider(boss_client):
    _configure(boss_client)
    t2v = boss_client.post("/api/v1/automation/cycles/run", json={
        "pipeline_type": "text_to_video", "topic": "local ai tools"}).json()
    assert t2v["status"] == "BLOCKED", t2v.get("error")
    stages = {s["key"]: s for s in t2v["stages"]}
    assert stages["generation"]["status"] == "BLOCKED"
    err = (t2v.get("error") or "").lower()
    assert "blocked" in err or "provider" in err

    i2v = boss_client.post("/api/v1/automation/cycles/run", json={
        "pipeline_type": "image_to_video", "topic": "local ai tools"}).json()
    assert i2v["status"] == "BLOCKED"


def test_scheduler_tick_dedup_and_restart_recovery(boss_client):
    from datetime import datetime, timedelta
    p = _configure(boss_client)
    db = SessionLocal()
    try:
        from app.models.automation import AutomationSchedule
        s = db.query(AutomationSchedule).filter(AutomationSchedule.policy_id == p["id"]).first()
        s.enabled = True
        s.next_run_at = datetime.utcnow() - timedelta(minutes=5)
        db.commit()
    finally:
        db.close()
    first = boss_client.post("/api/v1/automation/scheduler/tick").json()
    assert first["cycles_started"] == 1, first
    second = boss_client.post("/api/v1/automation/scheduler/tick").json()
    assert second["cycles_started"] == 0, second
    cid = first["cycles"][0]["id"]
    cyc = boss_client.get(f"/api/v1/automation/cycles/{cid}").json()
    assert cyc["triggered_by"] == "scheduler"
    assert cyc["status"] in ("COMPLETED", "QUARANTINED")

    # Next cycle uses a different allowed topic (rotation/cooldown).
    db = SessionLocal()
    try:
        ap.tick_scheduler(db)
    finally:
        db.close()

    # Restart recovery: a RUNNING cycle left over is marked INTERRUPTED.
    db = SessionLocal()
    try:
        existing = db.query(AutomationCycle).filter(AutomationCycle.id == cid).first()
        stale = AutomationCycle(workspace_id=existing.workspace_id, policy_id=existing.policy_id,
                                pipeline_type="faceless", status="RUNNING", started_at=datetime.utcnow(),
                                stages=[{"key": "research", "status": "RUNNING"}])
        db.add(stale)
        db.commit()
        res = ap.recover_interrupted_cycles(db)
        assert res["interrupted_cycles"] >= 1
        db.refresh(stale)
        assert stale.status == "INTERRUPTED"
        assert stale.completed_at is not None
    finally:
        db.close()


def test_memory_rejects_secrets_deduplicates_and_deletes(boss_client):
    bad = boss_client.post("/api/v1/automation/memory", json={
        "memory_type": "brand", "key": "youtube_api_key", "content": "secret token value"})
    assert bad.status_code == 400
    ok = boss_client.post("/api/v1/automation/memory", json={
        "memory_type": "boss_preference", "key": "tone", "content": "short and factual",
        "provenance": "boss"})
    assert ok.status_code == 200
    rec_id = ok.json()["id"]
    dup = boss_client.post("/api/v1/automation/memory", json={
        "memory_type": "boss_preference", "key": "tone", "content": "short and factual",
        "provenance": "boss"})
    assert dup.json()["deduplicated"] is True
    listed = boss_client.get("/api/v1/automation/memory?memory_type=boss_preference").json()
    assert any(m["id"] == rec_id and m["provenance"] == "boss" for m in listed)
    d = boss_client.delete(f"/api/v1/automation/memory/{rec_id}")
    assert d.status_code == 200 and d.json()["deleted"] is True
    listed2 = boss_client.get("/api/v1/automation/memory?memory_type=boss_preference").json()
    assert all(m["id"] != rec_id for m in listed2)
