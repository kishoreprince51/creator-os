"""Autonomous production and auto-publishing API."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
from typing import Any, Dict, Optional

from app.database import get_db
from app.deps import get_workspace_id, require_boss
from app.models.automation import AutomationCycle, AutomationPolicy, BossReport
from app.services import autonomous_pipeline as svc
from app.services import memory_service as mem

router = APIRouter(prefix="/automation", tags=["automation"])


class PolicyCreate(BaseModel):
    name: Optional[str] = None
    allowed_topics: Optional[list] = None
    prohibited_topics: Optional[list] = None
    platforms: Optional[list] = None
    auto_publish_enabled: Optional[bool] = None
    publishing_schedule: Optional[Dict[str, Any]] = None
    content_formats: Optional[list] = None
    quality_thresholds: Optional[Dict[str, Any]] = None
    generation_providers: Optional[Dict[str, Any]] = None
    research_sources: Optional[list] = None
    spending_limit: Optional[float] = None
    max_concurrent_cycles: Optional[int] = None
    repeat_cooldown_cycles: Optional[int] = None
    schedule: Optional[Dict[str, Any]] = None


class PauseRequest(BaseModel):
    scope: str = "all"  # all | publishing
    reason: Optional[str] = None


class CycleRunRequest(BaseModel):
    pipeline_type: str = "faceless"  # faceless | text_to_video | image_to_video
    topic: Optional[str] = None
    input_image: Optional[str] = None
    auto_publish: Optional[bool] = None
    policy_id: Optional[str] = None


class MemoryCreate(BaseModel):
    memory_type: str = Field(min_length=1, max_length=60)
    key: str = Field(min_length=1, max_length=200)
    content: Optional[str] = None
    content_json: Optional[Dict[str, Any]] = None
    provenance: Optional[str] = None
    source_id: Optional[str] = None
    confidence: Optional[float] = None
    ttl_days: Optional[int] = None


@router.get("/status")
def status(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    policy = svc.get_or_create_default_policy(db, workspace_id)
    from app.services import video_engines, voiceover_service, llm_service, analytics as analytics_svc, publishing as pub_svc
    counts = {
        "running": db.query(AutomationCycle).filter(AutomationCycle.workspace_id == workspace_id,
                                                    AutomationCycle.status == "RUNNING").count(),
        "completed": db.query(AutomationCycle).filter(AutomationCycle.workspace_id == workspace_id,
                                                      AutomationCycle.status == "COMPLETED").count(),
        "quarantined": db.query(AutomationCycle).filter(AutomationCycle.workspace_id == workspace_id,
                                                        AutomationCycle.status == "QUARANTINED").count(),
        "failed": db.query(AutomationCycle).filter(AutomationCycle.workspace_id == workspace_id,
                                                   AutomationCycle.status.in_(["FAILED", "BLOCKED"])).count(),
        "reports": db.query(BossReport).filter(BossReport.workspace_id == workspace_id).count(),
    }
    engines = [{"name": e.get("name"), "kind": e.get("kind"), "status": e.get("status")}
               for e in video_engines.list_engines()]
    return {
        "policy": svc.policy_to_dict(db, policy),
        "counts": counts,
        "providers": {
            "video_engines": engines,
            "tts": {"provider": "windows_sapi", "enabled": __import__("os").getenv("AUTOMATION_TTS_ENABLED", "false").lower() in ("1", "true", "yes"),
                    "fallback": "local_silent_track"},
            "llm": {"url": __import__("os").getenv("OLLAMA_URL", "http://localhost:11434"),
                    "enabled_for_scripts": __import__("os").getenv("AUTOMATION_LLM_SCRIPT", "false").lower() in ("1", "true", "yes"),
                    "fallback": "local_template"},
            "analytics": analytics_svc.capabilities(),
            "publishing_accounts": pub_svc.list_accounts(db, workspace_id),
        },
    }


@router.get("/policies")
def list_policies(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    rows = db.query(AutomationPolicy).filter(AutomationPolicy.workspace_id == workspace_id).all()
    if not rows:
        rows = [svc.get_or_create_default_policy(db, workspace_id)]
    return [svc.policy_to_dict(db, p) for p in rows]


@router.post("/policies")
def create_policy(body: PolicyCreate, db: Session = Depends(get_db),
                  workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    data = body.model_dump(exclude_none=True)
    p = svc.create_policy(db, workspace_id, data)
    return svc.policy_to_dict(db, p)


@router.patch("/policies/{policy_id}")
def patch_policy(policy_id: str, body: PolicyCreate, db: Session = Depends(get_db),
                 workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    p = svc.update_policy(db, workspace_id, policy_id, body.model_dump(exclude_none=True))
    if not p:
        raise HTTPException(404, "policy not found")
    return svc.policy_to_dict(db, p)


@router.post("/policies/{policy_id}/pause")
def pause(policy_id: str, body: PauseRequest, db: Session = Depends(get_db),
          workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    p = svc.pause_policy(db, workspace_id, policy_id, scope=body.scope, reason=body.reason)
    if not p:
        raise HTTPException(404, "policy not found")
    return svc.policy_to_dict(db, p)


@router.post("/policies/{policy_id}/resume")
def resume(policy_id: str, body: PauseRequest, db: Session = Depends(get_db),
           workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    p = svc.resume_policy(db, workspace_id, policy_id, scope=body.scope)
    if not p:
        raise HTTPException(404, "policy not found")
    return svc.policy_to_dict(db, p)


@router.post("/cycles/run")
def run_cycle(body: CycleRunRequest, db: Session = Depends(get_db),
              workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    if body.pipeline_type not in ("faceless", "text_to_video", "image_to_video"):
        raise HTTPException(400, "pipeline_type must be faceless, text_to_video or image_to_video")
    return svc.run_cycle(db, workspace_id, pipeline_type=body.pipeline_type, topic=body.topic,
                         input_image=body.input_image, auto_publish=body.auto_publish,
                         policy_id=body.policy_id, triggered_by="boss")


@router.get("/cycles")
def list_cycles(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    rows = db.query(AutomationCycle).filter(AutomationCycle.workspace_id == workspace_id).order_by(
        AutomationCycle.started_at.desc()).limit(50).all()
    return [svc.cycle_to_dict(c) for c in rows]


@router.get("/cycles/{cycle_id}")
def get_cycle(cycle_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    c = db.query(AutomationCycle).filter(AutomationCycle.id == cycle_id,
                                         AutomationCycle.workspace_id == workspace_id).first()
    if not c:
        raise HTTPException(404, "cycle not found")
    return svc.cycle_to_dict(c)


@router.post("/scheduler/tick")
def scheduler_tick(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id),
                   current_user=Depends(require_boss)):
    return svc.tick_scheduler(db)


@router.get("/reports")
def list_reports(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    rows = db.query(BossReport).filter(BossReport.workspace_id == workspace_id).order_by(
        BossReport.created_at.desc()).limit(50).all()
    return [svc.report_to_dict(r) for r in rows]


@router.get("/reports/{report_id}")
def get_report(report_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    r = db.query(BossReport).filter(BossReport.id == report_id, BossReport.workspace_id == workspace_id).first()
    if not r:
        raise HTTPException(404, "report not found")
    return svc.report_to_dict(r)


@router.get("/memory")
def list_memory(memory_type: Optional[str] = None, include_deleted: bool = False,
                db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return mem.memory_service.list(db, workspace_id, memory_type=memory_type, include_deleted=include_deleted)


@router.post("/memory")
def create_memory(body: MemoryCreate, db: Session = Depends(get_db),
                  workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    try:
        return mem.memory_service.store(db, workspace_id, body.memory_type, body.key,
                                        content=body.content, content_json=body.content_json,
                                        provenance=body.provenance, source_id=body.source_id,
                                        confidence=body.confidence, ttl_days=body.ttl_days)
    except mem.SecretInMemoryError as exc:
        raise HTTPException(400, str(exc))


@router.delete("/memory/{record_id}")
def delete_memory(record_id: str, db: Session = Depends(get_db),
                  workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    res = mem.memory_service.delete(db, workspace_id, record_id)
    if not res:
        raise HTTPException(404, "memory not found")
    return res


@router.get("/calendar")
def calendar(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    from app.models.automation import ContentCalendarEntry
    rows = db.query(ContentCalendarEntry).filter(
        ContentCalendarEntry.workspace_id == workspace_id).order_by(
        ContentCalendarEntry.created_at.desc()).limit(100).all()
    return [{"id": str(e.id), "cycle_id": str(e.cycle_id) if e.cycle_id else None, "topic": e.topic,
             "platform": e.platform, "format": e.format, "priority": e.priority, "status": e.status,
             "scheduled_for": e.scheduled_for.isoformat() if e.scheduled_for else None} for e in rows]
