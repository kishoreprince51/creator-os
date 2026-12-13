from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List, Any

from app.database import get_db
from app.deps import get_workspace_id, require_boss
from app.models import ProductionProject, ProductionScene, ProductionAsset, ProductionGenerationJob
from app.services.production import (
    create_project, list_projects, get_project, plan_project, list_scenes, get_scene,
    patch_spec, compile_scene, generate_scene, generate_voiceover, get_job, cancel_job,
    list_assets, approve_asset, continuity_check, quality, handover,
)

router = APIRouter(prefix="/production", tags=["production"])


class ProjectCreate(BaseModel):
    project_id: Optional[str] = None
    script_id: Optional[str] = None
    script_version: Optional[int] = None
    storyboard_id: Optional[str] = None
    storyboard_version: Optional[int] = None
    production_profile: Optional[str] = None
    budget: Optional[float] = None


class PlanRequest(BaseModel):
    scenes: Optional[List[dict]] = None


class GenerateRequest(BaseModel):
    job_type: str = "VIDEO"


class VoiceRequest(BaseModel):
    text: Optional[str] = None


class ApprovalRequest(BaseModel):
    decision: str
    reason: Optional[str] = None


@router.post("/projects")
def create_project_ep(body: ProjectCreate, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    p = create_project(db, workspace_id, body.dict())
    return {"id": str(p.id), "status": p.status}


@router.get("/projects")
def list_projects_ep(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return list_projects(db, workspace_id)


@router.get("/projects/{pid}")
def get_project_ep(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    r = get_project(db, pid, workspace_id)
    if not r:
        raise HTTPException(status_code=404, detail="not found")
    return r


@router.post("/projects/{pid}/plan")
def plan_ep(pid: str, body: PlanRequest = PlanRequest(), db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    p = plan_project(db, pid, workspace_id, body.scenes)
    if not p:
        raise HTTPException(status_code=404, detail="not found")
    return {"id": str(p.id), "status": p.status}


@router.get("/projects/{pid}/scenes")
def list_scenes_ep(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    r = list_scenes(db, pid, workspace_id)
    if r is None:
        raise HTTPException(status_code=404, detail="not found")
    return r


@router.get("/scenes/{sid}")
def get_scene_ep(sid: str, db: Session = Depends(get_db)):
    s = get_scene(db, sid)
    if not s:
        raise HTTPException(status_code=404, detail="not found")
    return {"id": str(s.id), "number": s.scene_number, "status": s.status, "specification": s.generation_specification}


@router.post("/scenes/{sid}/compile")
def compile_ep(sid: str, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    gs = compile_scene(db, sid)
    if not gs:
        raise HTTPException(status_code=404, detail="not found")
    return {"id": str(gs.id)}


@router.patch("/scenes/{sid}/specification")
def patch_spec_ep(sid: str, body: dict, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    s = patch_spec(db, sid, body)
    if not s:
        raise HTTPException(status_code=404, detail="not found")
    return {"ok": True}


@router.post("/scenes/{sid}/generate")
def generate_ep(sid: str, body: GenerateRequest, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    j = generate_scene(db, sid, workspace_id, body.job_type)
    if not j:
        raise HTTPException(status_code=404, detail="not found")
    return {"job_id": str(j.id), "status": j.status, "error": j.failure_reason}


@router.post("/scenes/{sid}/regenerate")
def regenerate_ep(sid: str, body: GenerateRequest, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    j = generate_scene(db, sid, workspace_id, body.job_type)
    if not j:
        raise HTTPException(status_code=404, detail="not found")
    return {"job_id": str(j.id), "status": j.status, "error": j.failure_reason}


@router.get("/jobs/{jid}")
def get_job_ep(jid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    r = get_job(db, jid, workspace_id)
    if not r:
        raise HTTPException(status_code=404, detail="not found")
    return r


@router.post("/jobs/{jid}/cancel")
def cancel_ep(jid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    ok = cancel_job(db, jid, workspace_id)
    if not ok:
        raise HTTPException(status_code=400, detail="cannot cancel")
    return {"ok": True}


@router.post("/images/generate")
def image_gen(db: Session = Depends(get_db), current_user=Depends(require_boss)):
    return {"status": "NOT_CONFIGURED", "message": "No image generation provider configured."}


@router.get("/images/{iid}")
def image_get(iid: str):
    return {"id": iid, "status": "NOT_CONFIGURED"}


@router.post("/videos/generate")
def video_gen(db: Session = Depends(get_db), current_user=Depends(require_boss)):
    return {"status": "NOT_CONFIGURED", "message": "No video generation provider configured."}


@router.get("/videos/{vid}")
def video_get(vid: str):
    return {"id": vid, "status": "NOT_CONFIGURED"}


@router.post("/voice/generate")
def voice_gen(sid: str, body: VoiceRequest = VoiceRequest(), db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    j = generate_voiceover(db, sid, workspace_id, body.text)
    if not j:
        raise HTTPException(status_code=404, detail="not found")
    return {"job_id": str(j.id), "status": j.status, "error": j.failure_reason}


@router.post("/music/generate")
def music_gen(db: Session = Depends(get_db), current_user=Depends(require_boss)):
    return {"status": "NOT_CONFIGURED", "message": "No music generation provider configured."}


@router.post("/sound-effects/generate")
def sfx_gen(db: Session = Depends(get_db), current_user=Depends(require_boss)):
    return {"status": "NOT_CONFIGURED", "message": "No sound effect provider configured."}


@router.post("/assets/{aid}/validate")
def validate_ep(aid: str, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    a = db.query(ProductionAsset).filter(ProductionAsset.id == aid).first()
    if not a:
        raise HTTPException(status_code=404, detail="not found")
    return {"id": str(a.id), "status": a.status, "checksum": a.checksum, "duration": a.duration}


@router.post("/scenes/{sid}/continuity-check")
def continuity_ep(sid: str, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    ca = continuity_check(db, sid)
    if not ca:
        raise HTTPException(status_code=404, detail="not found")
    return {"id": str(ca.id), "review_status": ca.review_status, "findings": ca.findings}


@router.get("/scenes/{sid}/quality")
def quality_ep(sid: str, db: Session = Depends(get_db)):
    r = quality(db, sid)
    if not r:
        raise HTTPException(status_code=404, detail="not found")
    return r


@router.get("/reviews")
def reviews_ep(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    assets = list_assets(db, workspace_id)
    return [a for a in assets if a["status"] == "NEEDS_REVIEW"]


@router.post("/assets/{aid}/approve")
def approve_ep(aid: str, body: ApprovalRequest, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    ap = approve_asset(db, aid, body.decision, body.reason, str(current_user.id))
    if not ap:
        raise HTTPException(status_code=404, detail="not found")
    return {"id": str(ap.id), "decision": ap.decision}


@router.post("/assets/{aid}/reject")
def reject_ep(aid: str, body: ApprovalRequest, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    ap = approve_asset(db, aid, "REJECTED", body.reason, str(current_user.id))
    if not ap:
        raise HTTPException(status_code=404, detail="not found")
    return {"id": str(ap.id), "decision": ap.decision}


@router.post("/projects/{pid}/handover")
def handover_ep(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    r = handover(db, pid, workspace_id)
    if not r:
        raise HTTPException(status_code=404, detail="not found")
    return r


@router.get("/projects/{pid}/handover")
def get_handover_ep(pid: str, db: Session = Depends(get_db)):
    from app.models import ProductionHandoverRecord
    items = db.query(ProductionHandoverRecord).filter(ProductionHandoverRecord.production_project_id == pid).all()
    return [{"id": str(i.id), "status": i.validation_status, "manifest": i.asset_manifest} for i in items]
