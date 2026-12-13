from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List

from app.database import get_db
from app.deps import get_workspace_id, require_boss
from app.models import CreativeProject, Script, Storyboard, StoryboardScene, GenerationJob, GeneratedAsset, AudioGenerationJob, GenerationProvider, GenerationModel, VoiceProfile
from app.models.creator import CreativeBrief
from app.services.creator import (
    create_project, generate_brief, approve_brief, generate_script, generate_storyboard,
    create_generation_job, create_voiceover_job, production_package, seed_creator_models,
)
from app.services.media_storage import LocalMediaStorage

router = APIRouter(prefix="/creator", tags=["creator"])
storage = LocalMediaStorage()


class ProjectCreate(BaseModel):
    title: str
    topic: Optional[str] = None
    objective: Optional[str] = None
    audience: Optional[str] = None
    language: str = "en"
    content_type: Optional[str] = None
    tone: Optional[str] = None
    target_duration: Optional[int] = None
    aspect_ratio: str = "16:9"
    budget_limit: Optional[float] = None
    project_id: Optional[str] = None


class BriefRequest(BaseModel):
    research_report_ids: Optional[List[str]] = None


class ScriptRequest(BaseModel):
    style: str = "short"


class StoryboardRequest(BaseModel):
    pass


class VoiceoverRequest(BaseModel):
    scene_id: Optional[str] = None
    text: str


def _get_project(db, pid, ws):
    cp = db.query(CreativeProject).filter(CreativeProject.id == pid, CreativeProject.workspace_id == ws).first()
    if not cp:
        raise HTTPException(status_code=404, detail="not found")
    return cp


@router.post("/projects")
def create_cp(body: ProjectCreate, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    cp = create_project(db, workspace_id, body.dict())
    return {"id": str(cp.id), "title": cp.title, "status": cp.status}


@router.get("/projects")
def list_cp(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    items = db.query(CreativeProject).filter(CreativeProject.workspace_id == workspace_id).order_by(CreativeProject.created_at.desc()).all()
    return [{"id": str(c.id), "title": c.title, "topic": c.topic, "status": c.status} for c in items]


@router.get("/projects/{pid}")
def get_cp(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    cp = _get_project(db, pid, workspace_id)
    return {"id": str(cp.id), "title": cp.title, "topic": cp.topic, "status": cp.status, "target_duration": cp.target_duration, "aspect_ratio": cp.aspect_ratio}


@router.patch("/projects/{pid}")
def patch_cp(pid: str, body: dict, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    cp = _get_project(db, pid, workspace_id)
    for k, v in body.items():
        if hasattr(cp, k):
            setattr(cp, k, v)
    db.commit()
    return {"ok": True}


@router.post("/projects/{pid}/brief")
def create_brief(pid: str, body: BriefRequest = BriefRequest(), db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    cp = _get_project(db, pid, workspace_id)
    brief = generate_brief(db, cp, body.research_report_ids)
    return {"id": str(brief.id), "status": brief.approval_status, "content": brief.brief_content}


@router.get("/projects/{pid}/brief")
def get_brief(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    cp = _get_project(db, pid, workspace_id)
    brief = db.query(CreativeBrief).filter(CreativeBrief.creative_project_id == cp.id).order_by(CreativeBrief.created_at.desc()).first()
    if not brief:
        return {"brief": None}
    return {"id": str(brief.id), "version": brief.brief_version, "content": brief.brief_content, "status": brief.approval_status}


@router.post("/projects/{pid}/brief/approve")
def approve_brief_ep(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    cp = _get_project(db, pid, workspace_id)
    brief = db.query(CreativeBrief).filter(CreativeBrief.creative_project_id == cp.id).order_by(CreativeBrief.created_at.desc()).first()
    if not brief:
        raise HTTPException(status_code=404, detail="no brief")
    approve_brief(db, brief, str(current_user.id))
    return {"status": brief.approval_status}


@router.post("/projects/{pid}/scripts/generate")
def gen_script(pid: str, body: ScriptRequest = ScriptRequest(), db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    cp = _get_project(db, pid, workspace_id)
    brief = db.query(CreativeBrief).filter(CreativeBrief.creative_project_id == cp.id).order_by(CreativeBrief.created_at.desc()).first()
    if not brief:
        raise HTTPException(status_code=400, detail="no brief")
    script = generate_script(db, cp, brief, body.style)
    return {"id": str(script.id), "version": script.version, "content": script.content}


@router.get("/projects/{pid}/scripts")
def list_scripts(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    cp = _get_project(db, pid, workspace_id)
    scripts = db.query(Script).filter(Script.creative_project_id == cp.id).order_by(Script.version.desc()).all()
    return [{"id": str(s.id), "version": s.version, "title": s.title, "content": s.content, "status": s.status} for s in scripts]


@router.patch("/scripts/{sid}")
def patch_script(sid: str, body: dict, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    s = db.query(Script).filter(Script.id == sid).first()
    if not s:
        raise HTTPException(status_code=404, detail="not found")
    cp = _get_project(db, str(s.creative_project_id), workspace_id)
    if "content" in body:
        s.content = body["content"]
    if "title" in body:
        s.title = body["title"]
    db.commit()
    return {"ok": True}


@router.post("/scripts/{sid}/approve")
def approve_script(sid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    s = db.query(Script).filter(Script.id == sid).first()
    if not s:
        raise HTTPException(status_code=404, detail="not found")
    _get_project(db, str(s.creative_project_id), workspace_id)
    s.status = "APPROVED"
    db.commit()
    return {"status": s.status}


@router.post("/projects/{pid}/storyboards/generate")
def gen_storyboard(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    cp = _get_project(db, pid, workspace_id)
    script = db.query(Script).filter(Script.creative_project_id == cp.id).order_by(Script.version.desc()).first()
    if not script:
        raise HTTPException(status_code=400, detail="no script")
    sb = generate_storyboard(db, cp, script)
    scenes = db.query(StoryboardScene).filter(StoryboardScene.storyboard_id == sb.id).order_by(StoryboardScene.scene_number).all()
    return {"id": str(sb.id), "version": sb.version, "scenes": [{"id": str(sc.id), "number": sc.scene_number, "title": sc.title, "narration": sc.narration, "prompt": sc.generation_prompt, "duration": sc.duration} for sc in scenes]}


@router.get("/projects/{pid}/storyboards")
def list_storyboards(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    cp = _get_project(db, pid, workspace_id)
    sbs = db.query(Storyboard).filter(Storyboard.creative_project_id == cp.id).order_by(Storyboard.version.desc()).all()
    out = []
    for sb in sbs:
        scenes = db.query(StoryboardScene).filter(StoryboardScene.storyboard_id == sb.id).order_by(StoryboardScene.scene_number).all()
        out.append({"id": str(sb.id), "version": sb.version, "status": sb.status, "scenes": [{"id": str(sc.id), "number": sc.scene_number, "title": sc.title, "narration": sc.narration, "visual": sc.visual_description, "prompt": sc.generation_prompt, "duration": sc.duration, "status": sc.status} for sc in scenes]})
    return out


@router.patch("/storyboards/{sid}/scenes/{scid}")
def patch_scene(scid: str, body: dict, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    sc = db.query(StoryboardScene).filter(StoryboardScene.id == scid).first()
    if not sc:
        raise HTTPException(status_code=404, detail="not found")
    sb = db.query(Storyboard).filter(Storyboard.id == sc.storyboard_id).first()
    _get_project(db, str(sb.creative_project_id), workspace_id)
    for k, v in body.items():
        if hasattr(sc, k):
            setattr(sc, k, v)
    db.commit()
    return {"ok": True}


@router.post("/storyboards/{sid}/approve")
def approve_storyboard(sid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    sb = db.query(Storyboard).filter(Storyboard.id == sid).first()
    if not sb:
        raise HTTPException(status_code=404, detail="not found")
    _get_project(db, str(sb.creative_project_id), workspace_id)
    sb.status = "APPROVED"
    db.commit()
    return {"status": sb.status}


@router.get("/models")
def list_models(db: Session = Depends(get_db)):
    providers = db.query(GenerationProvider).all()
    out = []
    for p in providers:
        models = db.query(GenerationModel).filter(GenerationModel.provider_id == p.id).all()
        out.append({"provider": p.provider_name, "type": p.provider_type, "status": p.status, "models": [{"id": str(m.id), "name": m.model_name, "version": m.model_version, "capabilities": m.capabilities, "availability": m.availability_status} for m in models]})
    return out


@router.post("/scenes/{scid}/generate")
def generate_scene(scid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    sc = db.query(StoryboardScene).filter(StoryboardScene.id == scid).first()
    if not sc:
        raise HTTPException(status_code=404, detail="not found")
    sb = db.query(Storyboard).filter(Storyboard.id == sc.storyboard_id).first()
    cp = _get_project(db, str(sb.creative_project_id), workspace_id)
    job = create_generation_job(db, cp, str(sc.id), "video_generation", {"prompt": sc.generation_prompt})
    sc.status = "QUEUED"
    db.commit()
    return {"job_id": str(job.id), "status": job.status, "error": job.error_details}


@router.get("/generation-jobs")
def list_jobs(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    # all jobs for projects in workspace
    projects = db.query(CreativeProject).filter(CreativeProject.workspace_id == workspace_id).all()
    ids = [p.id for p in projects]
    jobs = db.query(GenerationJob).filter(GenerationJob.creative_project_id.in_(ids)).all() if ids else []
    return [{"id": str(j.id), "project_id": str(j.creative_project_id), "scene_id": str(j.scene_id) if j.scene_id else None, "type": j.job_type, "status": j.status, "error": j.error_details} for j in jobs]


@router.get("/generation-jobs/{jid}")
def get_job(jid: str, db: Session = Depends(get_db)):
    j = db.query(GenerationJob).filter(GenerationJob.id == jid).first()
    if not j:
        raise HTTPException(status_code=404, detail="not found")
    return {"id": str(j.id), "status": j.status, "error": j.error_details, "estimated_cost": j.estimated_cost}


@router.post("/voiceovers/generate")
def gen_voiceover(body: VoiceoverRequest, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    # need project; infer from scene if provided
    if body.scene_id:
        sc = db.query(StoryboardScene).filter(StoryboardScene.id == body.scene_id).first()
        sb = db.query(Storyboard).filter(Storyboard.id == sc.storyboard_id).first()
        cp = _get_project(db, str(sb.creative_project_id), workspace_id)
    else:
        # find first project
        cp = db.query(CreativeProject).filter(CreativeProject.workspace_id == workspace_id).first()
        if not cp:
            raise HTTPException(status_code=400, detail="no project")
    job = create_voiceover_job(db, storage, cp, body.scene_id, body.text, f"media_storage/voiceovers/{cp.id}")
    return {"job_id": str(job.id), "status": job.status, "error": job.error_details, "output_asset_id": str(job.output_asset_id) if job.output_asset_id else None}


@router.post("/music/generate")
def gen_music(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    return {"status": "NOT_CONFIGURED", "message": "No music generation provider configured."}


@router.post("/sound-effects/generate")
def gen_sfx(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    return {"status": "NOT_CONFIGURED", "message": "No sound effects provider configured."}


@router.get("/projects/{pid}/review")
def review(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    cp = _get_project(db, pid, workspace_id)
    return {"project": str(cp.id), "status": cp.status, "message": "Manual review required."}


@router.post("/approvals")
def create_approval(body: dict, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    cp_id = body.get("creative_project_id")
    ap = CreativeApproval(id=__import__("uuid").uuid4(), creative_project_id=cp_id, object_type=body.get("object_type"), object_id=body.get("object_id"), requested_by=str(current_user.id), status="PENDING")
    db.add(ap); db.commit(); db.refresh(ap)
    return {"id": str(ap.id), "status": ap.status}


@router.get("/approvals")
def list_approvals(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    projects = db.query(CreativeProject).filter(CreativeProject.workspace_id == workspace_id).all()
    ids = [p.id for p in projects]
    items = db.query(CreativeApproval).filter(CreativeApproval.creative_project_id.in_(ids)).all() if ids else []
    return [{"id": str(a.id), "object_type": a.object_type, "status": a.status} for a in items]


@router.get("/projects/{pid}/package")
def get_package(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    cp = _get_project(db, pid, workspace_id)
    return production_package(db, cp)
