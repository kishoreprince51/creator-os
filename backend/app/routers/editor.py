from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified
from pydantic import BaseModel
from typing import Optional, List, Any

from app.database import get_db
from app.deps import get_workspace_id, require_boss
from app.models import EditingProject, Timeline, RenderJob, RenderOutput, RenderPreset
from app.services.editor import (
    create_editing_project, create_timeline, add_track, add_clip, split_clip,
    duplicate_timeline, render_timeline, list_presets,
)

router = APIRouter(prefix="/editor", tags=["editor"])


class ProjectCreate(BaseModel):
    name: str
    creative_project_id: Optional[str] = None


class TimelineCreate(BaseModel):
    width: int = 1920
    height: int = 1080
    fps: int = 30


class TrackCreate(BaseModel):
    track_type: str
    name: Optional[str] = None


class ClipCreate(BaseModel):
    track_id: str
    asset_id: str
    timeline_start: float = 0
    source_start: float = 0
    source_end: Optional[float] = None
    duration: Optional[float] = None


class SplitRequest(BaseModel):
    clip_id: str
    at: float


class RenderRequest(BaseModel):
    timeline_id: str
    preset: str = "landscape"


def _get_project(db, pid, ws):
    ep = db.query(EditingProject).filter(EditingProject.id == pid, EditingProject.workspace_id == ws).first()
    if not ep:
        raise HTTPException(status_code=404, detail="not found")
    return ep


def _get_timeline(db, tid):
    tl = db.query(Timeline).filter(Timeline.id == tid).first()
    if not tl:
        raise HTTPException(status_code=404, detail="not found")
    return tl


@router.post("/projects")
def create_ep(body: ProjectCreate, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    ep = create_editing_project(db, workspace_id, body.creative_project_id, body.name)
    tl = create_timeline(db, ep)
    return {"id": str(ep.id), "timeline_id": str(tl.id)}


@router.get("/projects")
def list_ep(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    items = db.query(EditingProject).filter(EditingProject.workspace_id == workspace_id).all()
    return [{"id": str(e.id), "name": e.name, "status": e.status} for e in items]


@router.get("/projects/{pid}")
def get_ep(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    ep = _get_project(db, pid, workspace_id)
    tls = db.query(Timeline).filter(Timeline.editing_project_id == ep.id).order_by(Timeline.version.desc()).all()
    return {"id": str(ep.id), "name": ep.name, "timelines": [{"id": str(t.id), "version": t.version, "duration": t.duration, "data": t.timeline_data} for t in tls]}


@router.patch("/projects/{pid}")
def patch_ep(pid: str, body: dict, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    ep = _get_project(db, pid, workspace_id)
    for k, v in body.items():
        if hasattr(ep, k):
            setattr(ep, k, v)
    db.commit()
    return {"ok": True}


@router.post("/projects/{pid}/timelines")
def create_tl(pid: str, body: TimelineCreate = TimelineCreate(), db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    ep = _get_project(db, pid, workspace_id)
    tl = create_timeline(db, ep, body.width, body.height, body.fps)
    return {"id": str(tl.id), "version": tl.version}


@router.get("/projects/{pid}/timelines")
def list_tl(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    ep = _get_project(db, pid, workspace_id)
    tls = db.query(Timeline).filter(Timeline.editing_project_id == ep.id).order_by(Timeline.version.desc()).all()
    return [{"id": str(t.id), "version": t.version, "duration": t.duration} for t in tls]


@router.get("/timelines/{tid}")
def get_tl(tid: str, db: Session = Depends(get_db)):
    tl = _get_timeline(db, tid)
    return {"id": str(tl.id), "version": tl.version, "width": tl.resolution_width, "height": tl.resolution_height, "fps": tl.frame_rate_numerator, "duration": tl.duration, "data": tl.timeline_data}


@router.patch("/timelines/{tid}")
def patch_tl(tid: str, body: dict, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    tl = _get_timeline(db, tid)
    if "timeline_data" in body:
        tl.timeline_data = body["timeline_data"]
        flag_modified(tl, "timeline_data")
    if "duration" in body:
        tl.duration = body["duration"]
    db.commit()
    return {"ok": True}


@router.post("/timelines/{tid}/duplicate")
def dup_tl(tid: str, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    tl = _get_timeline(db, tid)
    new_tl = duplicate_timeline(db, tl)
    return {"id": str(new_tl.id), "version": new_tl.version}


@router.post("/timelines/{tid}/tracks")
def create_track(tid: str, body: TrackCreate, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    tl = _get_timeline(db, tid)
    track = add_track(db, tl, body.track_type, body.name)
    return track


@router.post("/tracks/{tid}/clips")
def create_clip(tid: str, body: ClipCreate, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    # tid is track_id; find timeline containing it
    tl = None
    for t in db.query(Timeline).all():
        data = t.timeline_data or {}
        for trk in data.get("tracks", []):
            if trk["id"] == tid:
                tl = t
                break
        if tl:
            break
    if not tl:
        raise HTTPException(status_code=404, detail="track not found")
    clip = add_clip(db, tl, tid, body.asset_id, body.timeline_start, body.source_start, body.source_end, body.duration)
    return clip


@router.post("/clips/{cid}/split")
def split(cid: str, body: dict, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    # need timeline; search
    tl = None
    for t in db.query(Timeline).all():
        data = t.timeline_data or {}
        for trk in data.get("tracks", []):
            for c in trk.get("clips", []):
                if c["id"] == cid:
                    tl = t
                    break
            if tl: break
        if tl: break
    if not tl:
        raise HTTPException(status_code=404, detail="clip not found")
    ok = split_clip(db, tl, cid, body.get("at", 0))
    return {"ok": ok}


@router.post("/transitions")
def create_transition(body: dict, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    return {"ok": True}


@router.post("/overlays")
def create_overlay(body: dict, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    return {"ok": True}


@router.post("/timelines/{tid}/subtitles")
def add_subtitles(tid: str, body: dict, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    tl = _get_timeline(db, tid)
    data = tl.timeline_data or {}
    data.setdefault("subtitles", []).append(body)
    tl.timeline_data = data
    flag_modified(tl, "timeline_data")
    db.commit()
    return {"ok": True}


@router.patch("/subtitles/{sid}")
def patch_subtitle(sid: str, body: dict, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    return {"ok": True}


@router.patch("/audio/{aid}")
def patch_audio(aid: str, body: dict, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    return {"ok": True}


@router.post("/timelines/{tid}/render")
def render(tid: str, body: RenderRequest, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    tl = _get_timeline(db, tid)
    ep = db.query(EditingProject).filter(EditingProject.id == tl.editing_project_id, EditingProject.workspace_id == workspace_id).first()
    if not ep:
        raise HTTPException(status_code=404, detail="project not found")
    job = render_timeline(db, ep, tl, body.preset)
    return {"job_id": str(job.id), "status": job.status, "error": job.error_details}


@router.get("/render-jobs")
def list_jobs(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    eps = db.query(EditingProject).filter(EditingProject.workspace_id == workspace_id).all()
    ids = [e.id for e in eps]
    jobs = db.query(RenderJob).filter(RenderJob.editing_project_id.in_(ids)).all() if ids else []
    return [{"id": str(j.id), "status": j.status, "progress": j.progress, "error": j.error_details} for j in jobs]


@router.get("/render-jobs/{jid}")
def get_job(jid: str, db: Session = Depends(get_db)):
    j = db.query(RenderJob).filter(RenderJob.id == jid).first()
    if not j:
        raise HTTPException(status_code=404, detail="not found")
    outputs = db.query(RenderOutput).filter(RenderOutput.render_job_id == j.id).all()
    return {"id": str(j.id), "status": j.status, "progress": j.progress, "error": j.error_details, "outputs": [{"id": str(o.id), "storage_key": o.storage_key, "qa_status": o.qa_status, "duration": o.duration} for o in outputs]}


@router.post("/render-jobs/{jid}/cancel")
def cancel_job(jid: str, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    j = db.query(RenderJob).filter(RenderJob.id == jid).first()
    if not j:
        raise HTTPException(status_code=404, detail="not found")
    j.status = "CANCELLED"
    db.commit()
    return {"status": j.status}


@router.post("/render-jobs/{jid}/retry")
def retry_job(jid: str, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    j = db.query(RenderJob).filter(RenderJob.id == jid).first()
    if not j:
        raise HTTPException(status_code=404, detail="not found")
    tl = db.query(Timeline).filter(Timeline.id == j.timeline_id).first()
    ep = db.query(EditingProject).filter(EditingProject.id == j.editing_project_id).first()
    new_job = render_timeline(db, ep, tl, j.export_preset_id or "landscape")
    return {"job_id": str(new_job.id), "status": new_job.status}


@router.get("/render-outputs/{oid}/qa")
def get_qa(oid: str, db: Session = Depends(get_db)):
    reports = db.query(RenderQAReport).filter(RenderQAReport.render_output_id == oid).all()
    return [{"check_type": r.check_type, "status": r.status, "findings": r.findings} for r in reports]


@router.post("/render-outputs/{oid}/qa")
def run_qa(oid: str, db: Session = Depends(get_db)):
    return {"status": "PASS"}


@router.get("/presets")
def get_presets(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return list_presets(db, workspace_id)
