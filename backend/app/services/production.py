import hashlib
import json
import subprocess
from datetime import datetime
from pathlib import Path
from sqlalchemy.orm import Session

from app.models import (
    ProductionProject, ProductionScene, GenerationSpec, ProductionGenerationJob,
    GenerationJobEvent, ProductionAsset, CharacterProfile, ContinuityAssessment,
    AudioProductionAsset, GenerationApproval, ProductionHandoverRecord,
    StoryboardScene, Storyboard, CreativeProject, VoiceProfile,
)
from app.models.base import new_uuid
from app.services.media_storage import storage_root
from app.services.voiceover_service import generate as vo_generate
from app.services.safety import analyze_text


def _event(db, job_id, prev, new, etype, meta=None):
    db.add(GenerationJobEvent(id=new_uuid(), job_id=job_id, previous_status=prev, new_status=new, event_type=etype,
                              event_metadata=meta or {}))
    db.commit()


def _probe_duration(path: Path):
    try:
        r = subprocess.run(["ffprobe", "-v", "quiet", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
                           capture_output=True, text=True, timeout=60)
        return float(r.stdout.strip()) if r.stdout.strip() else None
    except Exception:
        return None


def create_project(db: Session, workspace_id: str, data: dict):
    p = ProductionProject(id=new_uuid(), workspace_id=workspace_id, project_id=data.get("project_id"),
                          script_id=data.get("script_id"), script_version=data.get("script_version"),
                          storyboard_id=data.get("storyboard_id"), storyboard_version=data.get("storyboard_version"),
                          production_profile=data.get("production_profile"), status="CREATED",
                          budget=data.get("budget"))
    db.add(p); db.commit(); db.refresh(p)
    return p


def list_projects(db, workspace_id):
    items = db.query(ProductionProject).filter(ProductionProject.workspace_id == workspace_id).all()
    return [{"id": str(i.id), "project_id": i.project_id, "status": i.status, "budget": i.budget,
             "actual_cost": i.actual_cost} for i in items]


def get_project(db, pid, workspace_id):
    p = db.query(ProductionProject).filter(ProductionProject.id == pid, ProductionProject.workspace_id == workspace_id).first()
    if not p:
        return None
    scenes = db.query(ProductionScene).filter(ProductionScene.production_project_id == p.id).order_by(ProductionScene.scene_number).all()
    return {"id": str(p.id), "project_id": p.project_id, "status": p.status, "budget": p.budget,
            "actual_cost": p.actual_cost, "scenes": [{"id": str(s.id), "number": s.scene_number, "status": s.status} for s in scenes]}


def plan_project(db, pid, workspace_id, scenes_data=None):
    p = db.query(ProductionProject).filter(ProductionProject.id == pid, ProductionProject.workspace_id == workspace_id).first()
    if not p:
        return None
    existing = db.query(ProductionScene).filter(ProductionScene.production_project_id == p.id).count()
    if existing == 0:
        # if scenes_data provided use it, else try storyboard
        data = scenes_data or []
        if not data and p.storyboard_id:
            sbs = db.query(StoryboardScene).filter(StoryboardScene.storyboard_id == p.storyboard_id).order_by(StoryboardScene.scene_number).all()
            data = [{"scene_number": s.scene_number, "storyboard_scene_id": str(s.id), "narration": s.narration,
                     "visual_description": s.visual_description, "generation_prompt": s.generation_prompt,
                     "negative_prompt": s.negative_prompt, "duration": s.duration} for s in sbs]
        for d in data:
            spec = {
                "scene_id": d.get("storyboard_scene_id"),
                "scene_number": d.get("scene_number"),
                "scene_type": d.get("scene_type", "TEXT_TO_VIDEO"),
                "duration_target_seconds": d.get("duration", 5),
                "aspect_ratio": "16:9",
                "visual_style": d.get("visual_style", "DOCUMENTARY"),
                "camera_motion": d.get("camera_motion", "STATIC"),
                "character_reference_ids": [],
                "source_asset_ids": [],
                "prompt": d.get("generation_prompt") or d.get("visual_description") or d.get("narration"),
                "negative_prompt": d.get("negative_prompt"),
                "required_output_count": 1,
                "evidence_claim_ids": [],
                "safety_status": "PENDING",
                "generation_status": "CREATED",
            }
            db.add(ProductionScene(id=new_uuid(), production_project_id=p.id,
                                   storyboard_scene_id=d.get("storyboard_scene_id"),
                                   scene_number=d.get("scene_number") or (len(data)), duration_target=d.get("duration"),
                                   generation_specification=spec, status="CREATED"))
        p.status = "PLANNED"
        db.commit()
    return p


def list_scenes(db, pid, workspace_id):
    p = db.query(ProductionProject).filter(ProductionProject.id == pid, ProductionProject.workspace_id == workspace_id).first()
    if not p:
        return None
    items = db.query(ProductionScene).filter(ProductionScene.production_project_id == p.id).order_by(ProductionScene.scene_number).all()
    return [{"id": str(i.id), "number": i.scene_number, "status": i.status, "duration": i.duration_target,
             "specification": i.generation_specification} for i in items]


def get_scene(db, sid):
    return db.query(ProductionScene).filter(ProductionScene.id == sid).first()


def patch_spec(db, sid, updates):
    s = get_scene(db, sid)
    if not s:
        return None
    spec = s.generation_specification or {}
    spec.update(updates)
    s.generation_specification = spec
    db.commit()
    return s


def compile_scene(db, sid):
    s = get_scene(db, sid)
    if not s:
        return None
    spec = s.generation_specification or {}
    # compile into GenerationSpec
    gs = GenerationSpec(id=new_uuid(), scene_id=s.id, task_type=spec.get("scene_type", "TEXT_TO_VIDEO"),
                        prompt=spec.get("prompt"), negative_prompt=spec.get("negative_prompt"),
                        parameters=spec, required_capabilities=[spec.get("scene_type", "TEXT_TO_VIDEO")],
                        cost_estimate=spec.get("estimated_cost"), approval_status="PENDING")
    db.add(gs); db.commit(); db.refresh(gs)
    s.status = "COMPILED"
    db.commit()
    return gs


def generate_scene(db, sid, workspace_id, job_type="VIDEO"):
    s = get_scene(db, sid)
    if not s:
        return None
    p = db.query(ProductionProject).filter(ProductionProject.id == s.production_project_id).first()
    spec = s.generation_specification or {}
    prompt = spec.get("prompt") or ""
    # pre-generation safety
    findings = analyze_text(prompt)
    hard = [f for f in findings if f["severity"] == "HIGH"]
    job = ProductionGenerationJob(id=new_uuid(), workspace_id=workspace_id, production_project_id=p.id, scene_id=s.id,
                                  job_type=job_type, status="CREATED")
    db.add(job); db.commit(); db.refresh(job)
    _event(db, job.id, "CREATED", "VALIDATING", "VALIDATION")
    if hard:
        job.status = "BLOCKED"
        job.failure_reason = "Hard safety violation in prompt"
        db.commit()
        _event(db, job.id, "VALIDATING", "BLOCKED", "SAFETY_BLOCK")
        return job
    # provider not configured for video/image/music/sfx
    job.status = "BLOCKED"
    job.failure_reason = f"No {job_type} generation provider configured."
    db.commit()
    _event(db, job.id, "VALIDATING", "BLOCKED", "PROVIDER_UNAVAILABLE")
    return job


def generate_voiceover(db, sid, workspace_id, text=None):
    s = get_scene(db, sid)
    if not s:
        return None
    p = db.query(ProductionProject).filter(ProductionProject.id == s.production_project_id).first()
    spec = s.generation_specification or {}
    text = text or spec.get("narration") or spec.get("prompt") or ""
    findings = analyze_text(text)
    hard = [f for f in findings if f["severity"] == "HIGH"]
    job = ProductionGenerationJob(id=new_uuid(), workspace_id=workspace_id, production_project_id=p.id, scene_id=s.id,
                                  job_type="VOICEOVER", status="CREATED")
    db.add(job); db.commit(); db.refresh(job)
    _event(db, job.id, "CREATED", "VALIDATING", "VALIDATION")
    if hard:
        job.status = "BLOCKED"; job.failure_reason = "Hard safety violation"; db.commit()
        _event(db, job.id, "VALIDATING", "BLOCKED", "SAFETY_BLOCK")
        return job
    job.status = "RUNNING"; job.submitted_at = datetime.utcnow(); db.commit()
    _event(db, job.id, "VALIDATING", "RUNNING", "SUBMITTED")
    try:
        out = storage_root() / "production" / str(p.id) / "voiceover" / f"{job.id}.wav"
        vo_generate(text, str(out))
        checksum = hashlib.sha256(out.read_bytes()).hexdigest()
        duration = _probe_duration(out)
        rel = str(out.relative_to(storage_root())).replace("\\", "/")
        pa = ProductionAsset(id=new_uuid(), production_project_id=p.id, scene_id=s.id, asset_type="voiceover",
                             asset_version=1, storage_reference=rel, checksum=checksum, duration=duration,
                             format="wav", status="NEEDS_REVIEW")
        db.add(pa); db.commit(); db.refresh(pa)
        aa = AudioProductionAsset(id=new_uuid(), production_project_id=p.id, scene_id=s.id, audio_category="voiceover",
                                  provider_id="windows_sapi", model_id="1.0", asset_id=str(pa.id),
                                  timing_metadata={"duration": duration}, rights_status="AUTHORIZED", approval_status="PENDING")
        db.add(aa); db.commit()
        job.status = "COMPLETED"; job.completed_at = datetime.utcnow(); db.commit()
        _event(db, job.id, "RUNNING", "COMPLETED", "RESULT_RECEIVED", {"asset_id": str(pa.id)})
        return job
    except Exception as e:
        job.status = "FAILED"; job.failure_reason = str(e); job.completed_at = datetime.utcnow(); db.commit()
        _event(db, job.id, "RUNNING", "FAILED", "FAILURE", {"error": str(e)})
        return job


def get_job(db, jid, workspace_id):
    j = db.query(ProductionGenerationJob).filter(ProductionGenerationJob.id == jid, ProductionGenerationJob.workspace_id == workspace_id).first()
    if not j:
        return None
    return {"id": str(j.id), "scene_id": str(j.scene_id) if j.scene_id else None, "type": j.job_type,
            "status": j.status, "error": j.failure_reason, "estimated_cost": j.estimated_cost,
            "actual_cost": j.actual_cost}


def cancel_job(db, jid, workspace_id):
    j = db.query(ProductionGenerationJob).filter(ProductionGenerationJob.id == jid, ProductionGenerationJob.workspace_id == workspace_id).first()
    if not j:
        return False
    if j.status in ("COMPLETED", "FAILED", "CANCELLED"):
        return False
    prev = j.status
    j.status = "CANCELLED"; db.commit()
    _event(db, j.id, prev, "CANCELLED", "CANCELLED")
    return True


def list_assets(db, workspace_id, project_id=None):
    q = db.query(ProductionAsset).join(ProductionProject, ProductionAsset.production_project_id == ProductionProject.id).filter(ProductionProject.workspace_id == workspace_id)
    if project_id:
        q = q.filter(ProductionAsset.production_project_id == project_id)
    items = q.all()
    return [{"id": str(i.id), "type": i.asset_type, "status": i.status, "duration": i.duration,
             "checksum": i.checksum, "storage_reference": i.storage_reference} for i in items]


def approve_asset(db, aid, decision, reason=None, user=None):
    a = db.query(ProductionAsset).filter(ProductionAsset.id == aid).first()
    if not a:
        return None
    ap = GenerationApproval(id=new_uuid(), production_asset_id=a.id, approved_by=user, decision=decision, reason=reason)
    db.add(ap); db.commit(); db.refresh(ap)
    a.status = "APPROVED" if decision == "APPROVED" else "REJECTED"
    db.commit()
    return ap


def continuity_check(db, sid):
    s = get_scene(db, sid)
    if not s:
        return None
    # heuristic: compare previous/next scene metadata presence
    others = db.query(ProductionScene).filter(ProductionScene.production_project_id == s.production_project_id,
                                              ProductionScene.id != s.id).all()
    findings = []
    if not (s.generation_specification or {}).get("character_reference_ids"):
        findings.append({"type": "NO_CHARACTER_REFERENCE", "severity": "LOW"})
    ca = ContinuityAssessment(id=new_uuid(), scene_id=s.id, compared_scene_ids=[str(o.id) for o in others],
                              assessment_metrics={"scenes_compared": len(others)}, findings=findings, review_status="NEEDS_REVIEW" if findings else "PASSED")
    db.add(ca); db.commit(); db.refresh(ca)
    return ca


def quality(db, sid):
    s = get_scene(db, sid)
    if not s:
        return None
    assets = db.query(ProductionAsset).filter(ProductionAsset.scene_id == s.id).all()
    return {"scene_id": str(s.id), "assets": [{"id": str(a.id), "type": a.asset_type, "status": a.status,
                                               "duration": a.duration, "checksum": a.checksum} for a in assets]}


def handover(db, pid, workspace_id):
    p = db.query(ProductionProject).filter(ProductionProject.id == pid, ProductionProject.workspace_id == workspace_id).first()
    if not p:
        return None
    scenes = db.query(ProductionScene).filter(ProductionScene.production_project_id == p.id).all()
    manifest = []
    missing = []
    for s in scenes:
        assets = db.query(ProductionAsset).filter(ProductionAsset.scene_id == s.id, ProductionAsset.status == "APPROVED").all()
        if not assets:
            missing.append(s.scene_number)
        for a in assets:
            manifest.append({"scene_id": str(s.id), "scene_number": s.scene_number, "asset_id": str(a.id),
                             "asset_type": a.asset_type, "storage_reference": a.storage_reference,
                             "checksum": a.checksum, "duration": a.duration})
    status = "READY" if not missing else "INCOMPLETE"
    h = ProductionHandoverRecord(id=new_uuid(), production_project_id=p.id, handover_version=1,
                                 asset_manifest=manifest, validation_status=status)
    db.add(h); db.commit(); db.refresh(h)
    return {"id": str(h.id), "status": status, "manifest": manifest, "missing_scenes": missing}
