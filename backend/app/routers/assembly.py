from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List

from app.database import get_db
from app.deps import get_workspace_id, require_boss
from app.models import ProductionAsset, AudioMixProfile, ExportVariant, ProductionRenderJob, DeliveryPackage
from app.services.assembly import (
    assemble_timeline, assembly_status, mappings, sync_check, get_sync_report,
    list_profiles, create_render_plan, render, run_qa, get_qa, create_variant,
    delivery_package, get_package, ensure_profiles,
)

router = APIRouter(tags=["assembly"])


class AssetRegister(BaseModel):
    scene_id: Optional[str] = None
    asset_type: str
    storage_reference: str
    duration: Optional[float] = None
    checksum: Optional[str] = None
    status: str = "APPROVED"


class PlanRequest(BaseModel):
    timeline_id: str
    profile_id: Optional[str] = None


class QARequest(BaseModel):
    pass


class VariantRequest(BaseModel):
    timeline_id: str
    profile_ids: List[str]


class AudioProfileCreate(BaseModel):
    project_id: Optional[str] = None
    profile_name: str
    normalization_settings: Optional[dict] = None
    ducking_settings: Optional[dict] = None
    gain_settings: Optional[dict] = None
    compression_settings: Optional[dict] = None


@router.post("/production/projects/{pid}/assets")
def register_asset(pid: str, body: AssetRegister, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    a = ProductionAsset(id=__import__("uuid").uuid4(), production_project_id=pid, scene_id=body.scene_id,
                        asset_type=body.asset_type, storage_reference=body.storage_reference,
                        duration=body.duration, checksum=body.checksum, status=body.status)
    db.add(a); db.commit(); db.refresh(a)
    return {"id": str(a.id)}


@router.post("/production/{pid}/assemble-timeline")
def assemble_ep(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    r = assemble_timeline(db, workspace_id, pid)
    if not r:
        raise HTTPException(status_code=404, detail="not found")
    if isinstance(r, dict) and r.get("missing_scenes"):
        return {"status": "FAILED", "missing_scenes": r["missing_scenes"]}
    return {"status": "COMPLETED", "timeline_id": str(r["timeline"].id), "editing_project_id": str(r["editing_project"].id)}


@router.get("/production/{pid}/assembly-status")
def asm_status_ep(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return assembly_status(db, workspace_id, pid)


@router.get("/production/{pid}/timeline-mappings")
def mappings_ep(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return mappings(db, workspace_id, pid)


@router.post("/timeline/{tid}/synchronization-check")
def sync_ep(tid: str, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    r = sync_check(db, tid)
    if not r:
        raise HTTPException(status_code=404, detail="not found")
    return {"id": str(r.id), "findings": r.findings}


@router.get("/timeline/{tid}/synchronization-report")
def sync_report_ep(tid: str, db: Session = Depends(get_db)):
    return get_sync_report(db, tid)


@router.get("/audio/profiles")
def audio_profiles(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    items = db.query(AudioMixProfile).filter(AudioMixProfile.workspace_id == workspace_id).all()
    return [{"id": str(i.id), "name": i.profile_name, "version": i.version} for i in items]


@router.post("/audio/profiles")
def create_audio_profile(body: AudioProfileCreate, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    p = AudioMixProfile(id=__import__("uuid").uuid4(), workspace_id=workspace_id, project_id=body.project_id,
                        profile_name=body.profile_name, normalization_settings=body.normalization_settings,
                        ducking_settings=body.ducking_settings, gain_settings=body.gain_settings,
                        compression_settings=body.compression_settings)
    db.add(p); db.commit(); db.refresh(p)
    return {"id": str(p.id)}


@router.patch("/audio/profiles/{aid}")
def patch_audio_profile(aid: str, body: dict, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    p = db.query(AudioMixProfile).filter(AudioMixProfile.id == aid).first()
    if not p:
        raise HTTPException(status_code=404, detail="not found")
    for k, v in body.items():
        if hasattr(p, k):
            setattr(p, k, v)
    db.commit()
    return {"ok": True}


@router.get("/export-profiles")
def export_profiles(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return list_profiles(db, workspace_id)


@router.post("/production/{pid}/create-variants")
def create_variants_ep(pid: str, body: VariantRequest, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    out = []
    for profile_id in body.profile_ids:
        v = create_variant(db, workspace_id, pid, body.timeline_id, profile_id)
        if v:
            out.append({"id": str(v.id), "render_job_id": str(v.render_job_id) if v.render_job_id else None,
                        "aspect": v.aspect_ratio, "status": v.qa_status})
    return out


@router.get("/production/{pid}/variants")
def variants_ep(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    items = db.query(ExportVariant).filter(ExportVariant.workspace_id == workspace_id, ExportVariant.project_id == pid).all()
    return [{"id": str(i.id), "aspect": i.aspect_ratio, "resolution": i.resolution, "qa": i.qa_status} for i in items]


@router.post("/render/jobs")
def create_render_job(body: PlanRequest, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    plan = create_render_plan(db, workspace_id, body.timeline_id, body.profile_id)
    if not plan:
        raise HTTPException(status_code=404, detail="timeline not found")
    job = render(db, workspace_id, plan.id)
    return {"job_id": str(job.id), "status": job.status, "error": job.error_details}


@router.get("/render/jobs/{jid}")
def get_render_job(jid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    j = db.query(ProductionRenderJob).filter(ProductionRenderJob.id == jid, ProductionRenderJob.workspace_id == workspace_id).first()
    if not j:
        raise HTTPException(status_code=404, detail="not found")
    return {"id": str(j.id), "status": j.status, "output_path": j.output_path, "checksum": j.output_checksum,
            "error": j.error_details}


@router.post("/render/jobs/{jid}/cancel")
def cancel_render(jid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    j = db.query(ProductionRenderJob).filter(ProductionRenderJob.id == jid, ProductionRenderJob.workspace_id == workspace_id).first()
    if not j:
        raise HTTPException(status_code=404, detail="not found")
    if j.status in ("COMPLETED", "FAILED", "CANCELLED"):
        raise HTTPException(status_code=400, detail="cannot cancel")
    j.status = "CANCELLED"; db.commit()
    return {"status": j.status}


@router.post("/render/jobs/{jid}/retry")
def retry_render(jid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    j = db.query(ProductionRenderJob).filter(ProductionRenderJob.id == jid, ProductionRenderJob.workspace_id == workspace_id).first()
    if not j:
        raise HTTPException(status_code=404, detail="not found")
    job = render(db, workspace_id, j.render_plan_id)
    return {"job_id": str(job.id), "status": job.status}


@router.get("/render/jobs/{jid}/logs")
def render_logs(jid: str, db: Session = Depends(get_db)):
    from app.models import RenderJobEvent
    items = db.query(RenderJobEvent).filter(RenderJobEvent.render_job_id == jid).all()
    return [{"event": i.event_type, "status": i.new_status, "data": i.event_data} for i in items]


@router.post("/render/{jid}/qa")
def qa_ep(jid: str, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    r = run_qa(db, jid)
    if not r:
        raise HTTPException(status_code=404, detail="not found")
    return {"id": str(r.id), "status": r.final_status, "technical": r.technical_results, "audio": r.audio_results}


@router.get("/render/{jid}/qa-report")
def qa_report_ep(jid: str, db: Session = Depends(get_db)):
    return get_qa(db, jid)


@router.post("/production/{pid}/delivery-package")
def delivery_ep(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    p = delivery_package(db, workspace_id, pid)
    return {"id": str(p.id), "status": p.validation_status, "manifest": p.output_manifest}


@router.get("/production/{pid}/delivery-package")
def get_delivery_ep(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    r = get_package(db, workspace_id, pid)
    if not r:
        raise HTTPException(status_code=404, detail="not found")
    return r


@router.get("/delivery-packages/{did}/verify")
def verify_delivery(did: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    p = db.query(DeliveryPackage).filter(DeliveryPackage.id == did, DeliveryPackage.workspace_id == workspace_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="not found")
    return {"id": str(p.id), "status": p.validation_status}
