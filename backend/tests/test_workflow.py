"""Tests for the workflow orchestration engine.

Stages are patched so the orchestration logic is deterministic. The honesty
rule is tested separately: a missing provider must block, never succeed.
"""
import pytest

from app.database import SessionLocal
from app.models import Project, Task, WorkflowRun, WorkflowStage
from app.services import workflow as wf_service


def test_parse_instruction_detects_reel_language_and_platforms():
    p = wf_service.parse_instruction("Create a 60 second Hindi Reel about AI for small business")
    assert p["language"] == "hi"
    assert p["content_type"] == "reel"
    assert p["target_duration"] == 60
    assert "instagram" in p["platforms"]
    assert "AI for small business" in p["topic"]


def test_parse_instruction_defaults_to_youtube_short():
    p = wf_service.parse_instruction("Generate a video about the ocean")
    assert p["content_type"] == "short"
    assert p["platforms"] == ["youtube"]


class _FakeWorkflow:
    @staticmethod
    def _run(db, wf):
        return wf_service.run_workflow(db, wf)


def _patch_stages(monkeypatch, behaviour):
    """behaviour(stage_key) -> (ok, output, code, message)."""
    def fake(key):
        def fn(db, wf, stage, caps):
            return behaviour(key)
        return fn
    patched = {k: fake(k) for k in wf_service._EXECUTORS}
    monkeypatch.setattr(wf_service, "_EXECUTORS", patched)


def test_workflow_persists_stages_and_blocks_on_approval(boss_client, monkeypatch):
    def behaviour(key):
        if key == "approval":
            return True, {"approval_id": "fake-approval"}, None, None
        return True, {"stage": key}, None, None
    _patch_stages(monkeypatch, behaviour)

    r = boss_client.post("/api/v1/workflows", json={"instruction": "Create a short about testing", "auto_start": False})
    assert r.status_code == 200, r.text
    created = r.json()
    assert created["status"] == "RUNNING"
    assert len(created["stages"]) == len(wf_service.STAGES)
    assert created["stages"][0]["status"] == "PENDING"

    db = SessionLocal()
    try:
        wf = db.query(WorkflowRun).filter(WorkflowRun.id == created["id"]).first()
        project = db.query(Project).filter(Project.id == wf.project_id).first()
        assert project is not None and project.topic
        stage_tasks = db.query(Task).filter(Task.task_type.like("STAGE_%")).count()
        assert stage_tasks >= len(wf_service.STAGES)
        wf_service.run_workflow(db, wf)
        db.refresh(wf)
        assert wf.status == "WAITING_FOR_APPROVAL"
        assert wf.completed_at is None
        statuses = [s.status for s in wf.stages]
        assert statuses[-1] == "PENDING"  # publishing waits for approval
        assert all(s == "SUCCEEDED" for s in statuses[:-1])
    finally:
        db.close()


def test_workflow_blocks_when_provider_is_missing(boss_client, monkeypatch):
    def behaviour(key):
        if key == "visuals":
            return False, {}, "NOT_CONFIGURED", "No image or video generation provider is configured."
        return True, {}, None, None
    _patch_stages(monkeypatch, behaviour)

    r = boss_client.post("/api/v1/workflows", json={"instruction": "Create a video about mountains", "auto_start": False})
    wf_id = r.json()["id"]

    detail = boss_client.get(f"/api/v1/workflows/{wf_id}").json()
    assert detail["stages"][0]["status"] == "PENDING"

    db = SessionLocal()
    try:
        wf = db.query(WorkflowRun).filter(WorkflowRun.id == wf_id).first()
        wf_service.run_workflow(db, wf)
        db.refresh(wf)
        assert wf.status == "BLOCKED"
        assert wf.blockers[0]["stage"] == "visuals"
        visuals = db.query(WorkflowStage).filter(WorkflowStage.workflow_id == wf.id,
                                                 WorkflowStage.stage_key == "visuals").first()
        assert visuals.status == "BLOCKED"
        assert visuals.error_code == "NOT_CONFIGURED"
    finally:
        db.close()


def test_capabilities_report_is_measured(boss_client):
    r = boss_client.get("/api/v1/workflows/capabilities")
    assert r.status_code == 200
    body = r.json()
    for key in ("llm", "tts", "ffmpeg", "whisper"):
        assert "available" in body[key]
        assert isinstance(body[key]["available"], bool)


def test_publish_stage_does_not_reuse_another_workflow_approval(boss_client):
    from app.models import Approval, PlatformAccount, Workspace
    from app.models.base import new_uuid
    db = SessionLocal()
    try:
        ws = db.query(Workspace).first()
        wf = wf_service.start_workflow(db, str(ws.id), "Create a short about approvals",
                                       actor_id=None, auto_start=False)
        db.add(PlatformAccount(id=new_uuid(), workspace_id=ws.id, platform="youtube",
                               platform_account_id="yt-test", display_name="YouTube test",
                               connection_status="CONNECTED", account_type="test",
                               capability_status="TEST_ONLY"))
        db.add(Approval(id=new_uuid(), workspace_id=ws.id, approval_type="PUBLISHING",
                        status="APPROVED", requested_by="test",
                        payload={"workflow_id": "another-workflow"}))
        db.commit()
        db.refresh(wf)
        stage = wf_service._stage_by_key(wf, "publish")
        ok, out, code, message = wf_service._stage_publish(db, wf, stage, {})
        assert ok is False
        assert code == "APPROVAL_REQUIRED", (code, message)
        # An approval that belongs to this workflow is accepted by the approval gate.
        db.add(Approval(id=new_uuid(), workspace_id=ws.id, approval_type="PUBLISHING",
                        status="APPROVED", requested_by="test",
                        payload={"workflow_id": str(wf.id)}))
        db.commit()
        ok2, out2, code2, message2 = wf_service._stage_publish(db, wf, stage, {})
        assert ok2 is False
        assert code2 == "NOT_CONFIGURED", (code2, message2)
    finally:
        db.close()


def test_resume_keeps_stage_history(boss_client, monkeypatch):
    _patch_stages(monkeypatch, lambda key: (False, {}, "NOT_CONFIGURED", f"{key} missing"))
    r = boss_client.post("/api/v1/workflows", json={"instruction": "Create a reel", "auto_start": False})
    wf_id = r.json()["id"]
    db = SessionLocal()
    try:
        wf = db.query(WorkflowRun).filter(WorkflowRun.id == wf_id).first()
        wf_service.run_workflow(db, wf)
        db.refresh(wf)
        assert wf.status == "BLOCKED"
    finally:
        db.close()

    _patch_stages(monkeypatch, lambda key: (True, {}, None, None))
    r2 = boss_client.post(f"/api/v1/workflows/{wf_id}/resume")
    assert r2.status_code == 200, r2.text
    assert r2.json()["status"] in ("WAITING_FOR_APPROVAL", "COMPLETED")
