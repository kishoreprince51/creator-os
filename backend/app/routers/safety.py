from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List, Any
from datetime import datetime

from app.database import get_db
from app.deps import get_workspace_id, require_boss
from app.models import *
from app.services.safety import *

router = APIRouter(prefix="/safety", tags=["safety"])


class AssessmentCreate(BaseModel):
    project_id: Optional[str] = None
    asset_id: Optional[str] = None
    assessment_stage: str = "SCRIPT"
    text_inputs: Optional[List[str]] = None
    metadata: Optional[dict] = None


class StopRequest(BaseModel):
    asset_id: Optional[str] = None
    reason: str = "Hard safety violation"


class ReviewDecision(BaseModel):
    assessment_id: str
    decision: str
    justification: Optional[str] = None


class RemediationCreate(BaseModel):
    project_id: Optional[str] = None
    original_asset_id: Optional[str] = None
    remediation_type: str = "EDIT"


class ClearanceRequest(BaseModel):
    project_id: str
    asset_id: Optional[str] = None
    checksum: Optional[str] = None
    metadata_version: Optional[str] = None
    destination: Optional[str] = None


@router.post("/assessments")
def create_assessment_ep(body: AssessmentCreate, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    ensure_seed(db, workspace_id)
    a = create_assessment(db, workspace_id, body.project_id, body.asset_id, body.assessment_stage, body.text_inputs, body.metadata)
    # if hard block, enforce stop
    if a.overall_status == "BLOCKED":
        enforce_stop(db, workspace_id, body.project_id, body.asset_id, "Hard safety violation")
    return {"id": str(a.id), "status": a.overall_status, "severity": a.overall_severity}


@router.get("/assessments/{aid}")
def get_assessment_ep(aid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    r = get_assessment(db, aid, workspace_id)
    if not r:
        raise HTTPException(status_code=404, detail="not found")
    return r


@router.get("/projects/{pid}/assessments")
def list_project_assessments(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return list_assessments(db, workspace_id, pid)


@router.get("/findings")
def list_findings(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    assess_ids = [a.id for a in db.query(SafetyAssessment).filter(SafetyAssessment.workspace_id == workspace_id).all()]
    items = db.query(SafetyFinding).filter(SafetyFinding.assessment_id.in_(assess_ids)).all() if assess_ids else []
    return [{"id": str(f.id), "assessment_id": str(f.assessment_id), "category": f.category, "severity": f.severity,
             "confidence": f.confidence, "reason_code": f.reason_code, "recommended_action": f.recommended_action} for f in items]


@router.get("/findings/{fid}")
def get_finding(fid: str, db: Session = Depends(get_db)):
    f = db.query(SafetyFinding).filter(SafetyFinding.id == fid).first()
    if not f:
        raise HTTPException(status_code=404, detail="not found")
    return {"id": str(f.id), "category": f.category, "severity": f.severity, "confidence": f.confidence,
            "evidence_reference": f.evidence_reference, "reason_code": f.reason_code}


@router.post("/projects/{pid}/stop")
def stop_project(pid: str, body: StopRequest, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    res = enforce_stop(db, workspace_id, pid, body.asset_id, body.reason)
    return res


@router.post("/projects/{pid}/resume")
def resume_project(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    # only if no open incidents
    incs = db.query(SafetyIncident).filter(SafetyIncident.workspace_id == workspace_id, SafetyIncident.project_id == pid, SafetyIncident.incident_status == "OPEN").all()
    if incs:
        raise HTTPException(status_code=403, detail="Open safety incidents")
    ge = SafetyGateEvent(id=new_uuid(), project_id=pid, gate_name="RESUME", previous_status="CONTENT_POLICY_BLOCKED", new_status="REASSESSMENT_PENDING", trigger_reason="Boss resume")
    db.add(ge); db.commit()
    return {"status": "REASSESSMENT_PENDING"}


@router.get("/projects/{pid}/gate-status")
def gate_status(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    assessments = db.query(SafetyAssessment).filter(SafetyAssessment.workspace_id == workspace_id, SafetyAssessment.project_id == pid).all()
    latest = max(assessments, key=lambda a: a.created_at) if assessments else None
    incs = db.query(SafetyIncident).filter(SafetyIncident.workspace_id == workspace_id, SafetyIncident.project_id == pid, SafetyIncident.incident_status == "OPEN").all()
    status = latest.overall_status if latest else "UNKNOWN"
    if incs:
        status = "BLOCKED"
    return {"project_id": pid, "safety_status": status, "open_incidents": len(incs)}


@router.get("/reviews")
def list_reviews_ep(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return list_reviews(db, workspace_id)


@router.post("/reviews/{rid}/decision")
def review_decision(rid: str, body: ReviewDecision, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    # rid is assessment_id? We'll treat as assessment
    r = create_review_decision(db, body.assessment_id, "boss", body.decision, body.justification)
    return r


@router.get("/quarantine")
def list_quarantine_ep(db: Session = Depends(get_db)):
    return list_quarantine(db)


@router.get("/quarantine/{qid}")
def get_quarantine(qid: str, db: Session = Depends(get_db)):
    q = db.query(SafetyQuarantine).filter(SafetyQuarantine.id == qid).first()
    if not q:
        raise HTTPException(status_code=404, detail="not found")
    return {"id": str(q.id), "asset_id": q.asset_id, "reason": q.quarantine_reason, "access_restriction": q.access_restriction}


@router.post("/projects/{pid}/remediation")
def create_remediation_ep(pid: str, body: RemediationCreate, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    return create_remediation(db, pid, body.original_asset_id, body.remediation_type)


@router.get("/remediation/{rid}")
def get_remediation(rid: str, db: Session = Depends(get_db)):
    r = db.query(SafetyRemediation).filter(SafetyRemediation.id == rid).first()
    if not r:
        raise HTTPException(status_code=404, detail="not found")
    return {"id": str(r.id), "project_id": r.project_id, "status": r.remediation_status, "type": r.remediation_type}


@router.get("/policies")
def list_policies_ep(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    ensure_seed(db, workspace_id)
    return list_policies(db)


@router.post("/policies/refresh")
def refresh_policies(db: Session = Depends(get_db), current_user=Depends(require_boss)):
    return {"status": "NO_AUTO_REFRESH", "message": "Manual review required"}


@router.get("/policies/changes")
def policy_changes(db: Session = Depends(get_db)):
    return []


@router.post("/publishing/clearance")
def publishing_clearance_ep(body: ClearanceRequest, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return publishing_clearance(db, workspace_id, body.project_id, body.asset_id, body.checksum, body.metadata_version, body.destination)


@router.get("/dashboard")
def dashboard_ep(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    ensure_seed(db, workspace_id)
    return dashboard(db, workspace_id)
