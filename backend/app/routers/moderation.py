from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

from app.database import get_db
from app.deps import get_workspace_id, require_boss
from app.services import moderation as svc

router = APIRouter(prefix="/moderation", tags=["moderation"])


class AnalyzeText(BaseModel):
    project_id: Optional[str] = None
    asset_id: Optional[str] = None
    stage: str = "SCRIPT"
    texts: Optional[List[str]] = None
    metadata: Optional[dict] = None
    checksum: Optional[str] = None
    passport_id: Optional[str] = None


class AnalyzeMedia(AnalyzeText):
    transcript: Optional[str] = None


class ReviewBody(BaseModel):
    run_id: str
    action: str
    justification: Optional[str] = None


class AppealBody(BaseModel):
    run_id: str
    reason: str


class RemediationBody(BaseModel):
    run_id: str
    project_id: Optional[str] = None
    asset_id: Optional[str] = None
    remediation_type: str = "EDIT"
    instructions: Optional[str] = None


class GateBody(BaseModel):
    project_id: str
    asset_id: str
    checksum: Optional[str] = None
    destination: str
    passport_id: Optional[str] = None
    allow_boss_override: bool = False


class PlatformVerify(BaseModel):
    platform: str
    version: str
    effective_date: Optional[datetime] = None


@router.post("/analyze-text")
def analyze_text(body: AnalyzeText, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    run, findings = svc.analyze_text_only(db, workspace_id, body.project_id, body.asset_id, body.stage,
                                           body.texts, body.metadata, body.checksum, body.passport_id)
    return {"run_id": str(run.id), "decision": run.decision, "severity": run.severity,
            "status": run.status, "findings": len(findings)}


@router.post("/analyze-media")
def analyze_media(body: AnalyzeMedia, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    run, findings = svc.analyze_media(db, workspace_id, body.project_id, body.asset_id, body.stage,
                                       body.transcript, body.metadata, body.checksum, body.passport_id)
    return {"run_id": str(run.id), "decision": run.decision, "severity": run.severity,
            "status": run.status, "findings": len(findings),
            "visual_moderation": "NOT_CONFIGURED", "audio_moderation": "TRANSCRIPT_ONLY"}


@router.post("/analyze")
def analyze(body: AnalyzeMedia, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    if body.transcript:
        return analyze_media(body, db, workspace_id)
    return analyze_text(body, db, workspace_id)


@router.get("/runs")
def runs(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return svc.list_runs(db, workspace_id)


@router.get("/runs/{run_id}")
def get_run(run_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    r = svc.get_run(db, workspace_id, run_id)
    if not r:
        raise HTTPException(404, "run not found")
    return r


@router.get("/findings")
def findings(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return svc.list_findings(db, workspace_id)


@router.post("/reviews")
def review(body: ReviewBody, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id),
           current_user=Depends(require_boss)):
    rec, err = svc.review(db, workspace_id, body.run_id, getattr(current_user, "email", "boss"),
                           body.action, body.justification)
    if err:
        raise HTTPException(403, err)
    return {"id": str(rec.id), "action": rec.action}


@router.post("/appeals")
def appeal(body: AppealBody, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id),
           current_user=Depends(require_boss)):
    a = svc.create_appeal(db, workspace_id, body.run_id, getattr(current_user, "email", "boss"), body.reason)
    if not a:
        raise HTTPException(404, "run not found")
    return {"id": str(a.id), "status": a.status}


@router.post("/remediation")
def remediation(body: RemediationBody, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id),
                 current_user=Depends(require_boss)):
    r = svc.create_remediation(db, workspace_id, body.run_id, body.project_id, body.asset_id,
                                body.remediation_type, body.instructions, getattr(current_user, "email", "boss"))
    if not r:
        raise HTTPException(404, "run not found")
    return {"id": str(r.id), "status": r.status}


@router.get("/policies")
def policies(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return svc.list_policies(db, workspace_id)


@router.get("/platform-policies")
def platform_policies(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return svc.platform_policies(db)


@router.post("/platform-policies/verify")
def verify_platform(body: PlatformVerify, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id),
                    current_user=Depends(require_boss)):
    r = svc.verify_platform_policy(db, workspace_id, body.platform, body.version, body.effective_date,
                                    getattr(current_user, "email", "boss"))
    if not r:
        raise HTTPException(404, "platform policy source not found")
    return r


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return svc.dashboard(db, workspace_id)


@router.get("/audit")
def audit(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return svc.audit_events(db, workspace_id)


@router.post("/gate/check")
def gate(body: GateBody, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return svc.publish_gate(db, workspace_id, body.project_id, body.asset_id, body.checksum,
                             body.destination, body.passport_id, body.allow_boss_override)
