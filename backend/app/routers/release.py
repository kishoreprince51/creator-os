from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List

from app.database import get_db
from app.deps import get_workspace_id, require_boss
from app.services import release as svc

router = APIRouter(prefix="/releases", tags=["releases"])


class EvaluateBody(BaseModel):
    project_id: Optional[str] = None
    asset_id: str
    asset_version: int = 1
    checksum: str
    destination: str
    destination_account_id: str
    passport_id: Optional[str] = None
    rights_assessment_id: Optional[str] = None
    moderation_run_id: Optional[str] = None
    qa_report_id: Optional[str] = None
    disclosure: Optional[dict] = None


class ApprovalBody(BaseModel):
    explanation: Optional[str] = None
    obligations: Optional[List[str]] = None
    expires_days: int = 7


class ReasonBody(BaseModel):
    reason: Optional[str] = None


class AuthBody(BaseModel):
    asset_id: str
    asset_version: int = 1
    checksum: str
    destination: str
    destination_account_id: str


@router.post("/clearance/evaluate")
def evaluate(body: EvaluateBody, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id),
             current_user=Depends(require_boss)):
    run, err = svc.evaluate(db, workspace_id, body.project_id, body.asset_id, body.asset_version,
                             body.checksum, body.destination, body.destination_account_id,
                             body.passport_id, body.rights_assessment_id, body.moderation_run_id,
                             body.qa_report_id, body.disclosure, getattr(current_user, "email", "boss"))
    if err:
        raise HTTPException(400, err)
    return svc.get_run(db, workspace_id, str(run.id))


@router.get("/clearance")
def list_clearance(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return svc.list_runs(db, workspace_id)


@router.get("/clearance/{cid}")
def get_clearance(cid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    r = svc.get_run(db, workspace_id, cid)
    if not r:
        raise HTTPException(404, "clearance not found")
    return r


@router.get("/clearance/{cid}/destinations")
def destinations(cid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    r = svc.get_run(db, workspace_id, cid)
    if not r:
        raise HTTPException(404, "clearance not found")
    return r["destinations"]


@router.post("/clearance/{cid}/approve")
def approve(cid: str, body: ApprovalBody, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id),
            current_user=Depends(require_boss)):
    a, err = svc.approve(db, workspace_id, cid, getattr(current_user, "email", "boss"),
                          body.explanation, body.obligations, body.expires_days)
    if err:
        raise HTTPException(403, err)
    return {"id": str(a.id), "decision": a.decision, "expires_at": a.expires_at.isoformat() if a.expires_at else None}


@router.post("/clearance/{cid}/reject")
def reject(cid: str, body: ReasonBody, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id),
           current_user=Depends(require_boss)):
    r = svc.reject(db, workspace_id, cid, getattr(current_user, "email", "boss"), body.reason or "Rejected")
    if not r:
        raise HTTPException(404, "clearance not found")
    return {"status": r.status}


@router.post("/clearance/{cid}/request-changes")
def request_changes(cid: str, body: ReasonBody, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id),
                    current_user=Depends(require_boss)):
    r = svc.reject(db, workspace_id, cid, getattr(current_user, "email", "boss"), body.reason or "Changes requested")
    if not r:
        raise HTTPException(404, "clearance not found")
    return {"status": "CHANGES_REQUESTED"}


@router.post("/clearance/{cid}/revoke")
def revoke(cid: str, body: ReasonBody, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id),
           current_user=Depends(require_boss)):
    r = svc.revoke(db, workspace_id, cid, getattr(current_user, "email", "boss"), body.reason or "Revoked")
    if not r:
        raise HTTPException(404, "clearance not found")
    return {"status": r.status}


@router.get("/clearance/{cid}/evidence")
def evidence(cid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    p = svc.evidence_package(db, workspace_id, cid)
    if not p:
        raise HTTPException(404, "clearance not found")
    return p


@router.post("/clearance/{cid}/revalidate")
def revalidate(cid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id),
               current_user=Depends(require_boss)):
    r, result = svc.revalidate(db, workspace_id, cid, getattr(current_user, "email", "boss"))
    if not r:
        raise HTTPException(404, result)
    return {"status": r.status, "result": result}


@router.get("/policies")
def policies(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    from app.services.moderation import platform_policies
    return platform_policies(db)


@router.get("/destinations")
def destinations_list(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    from app.models import DestinationAccountEligibility
    items = db.query(DestinationAccountEligibility).filter(DestinationAccountEligibility.workspace_id == workspace_id).all()
    return [{"platform": i.platform, "account_id": i.account_id, "account_type": i.account_type,
             "authorization_status": i.authorization_status, "api_access_status": i.api_access_status,
             "app_review_status": i.app_review_status} for i in items]


@router.get("/authorization")
def authorization_list(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    from app.models import ReleaseAuthorization
    items = db.query(ReleaseAuthorization).order_by(ReleaseAuthorization.created_at.desc()).limit(100).all()
    return [{"id": str(i.id), "asset_id": i.asset_id, "destination": i.destination,
             "authorized": i.authorized, "decision": i.decision, "blockers": i.blockers,
             "created_at": i.created_at.isoformat()} for i in items]


@router.post("/authorization/check")
def authorization_check(body: AuthBody, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return svc.authorization_check(db, workspace_id, body.asset_id, body.asset_version, body.checksum,
                                    body.destination, body.destination_account_id)


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return svc.dashboard(db, workspace_id)


@router.get("/audit")
def audit(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return svc.audit_events(db, workspace_id)
