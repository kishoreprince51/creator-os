from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List, Any
from datetime import datetime

from app.database import get_db
from app.deps import get_workspace_id, require_boss
from app.models import *
from app.services.compliance import *
from app.services.compliance import ensure_seed

router = APIRouter(prefix="/compliance", tags=["compliance"])


class RightsHolderCreate(BaseModel):
    holder_type: str
    holder_name: str
    contact_reference: Optional[str] = None
    verification_status: str = "UNVERIFIED"


class RightsCreate(BaseModel):
    asset_id: str
    rights_holder_id: Optional[str] = None
    license_id: Optional[str] = None
    source_url: Optional[str] = None
    source_type: Optional[str] = None
    permission_scope: Optional[dict] = None
    commercial_permission: str = "UNKNOWN"
    modification_permission: str = "UNKNOWN"
    distribution_permission: str = "UNKNOWN"
    evidence_reference: Optional[str] = None
    status: str = "PENDING_REVIEW"


class PermissionCreate(BaseModel):
    operation: str
    permitted: str
    scope: Optional[dict] = None
    granted_by: Optional[str] = None
    evidence_reference: Optional[str] = None
    expiration_date: Optional[datetime] = None


class ConsentCreate(BaseModel):
    person_reference: str
    consent_type: str
    scope: Optional[dict] = None
    permitted_use: Optional[dict] = None
    commercial_permission: str = "UNKNOWN"
    distribution_permission: str = "UNKNOWN"
    consent_document_reference: Optional[str] = None
    expires_at: Optional[datetime] = None
    verification_status: str = "UNVERIFIED"


class PolicyCreate(BaseModel):
    policy_name: str
    policy_type: str
    jurisdiction: str
    source_url: Optional[str] = None
    version: Optional[str] = None
    applicability: Optional[str] = None
    status: str = "NEEDS_REVIEW"


class AssessmentCreate(BaseModel):
    project_id: Optional[str] = None
    asset_id: Optional[str] = None
    destination_platform: Optional[str] = None
    jurisdiction: Optional[str] = None


class DisclosureCreate(BaseModel):
    asset_id: str
    disclosure_type: str
    platform: Optional[str] = None
    classification: str
    policy_reference: Optional[str] = None
    disclosure_text: Optional[str] = None
    manual_action_required: str = "false"
    confirmation_status: str = "PENDING"


class DisclosureAssess(BaseModel):
    asset_id: str
    ai_used: bool = False
    realistic_person_or_event: bool = False
    routine_editing: bool = False


class OriginalityAssess(BaseModel):
    source_asset_id: str
    compared_asset_id: str
    similarity_type: str
    score: Optional[float] = None
    model_or_algorithm: Optional[str] = None
    evidence_reference: Optional[str] = None
    assessment_status: str = "PENDING"


class PassportGenerate(BaseModel):
    asset_id: str
    project_id: Optional[str] = None


class ReviewCreate(BaseModel):
    project_id: Optional[str] = None
    asset_id: Optional[str] = None
    case_type: str
    description: Optional[str] = None
    evidence: Optional[dict] = None
    assigned_reviewer: Optional[str] = None
    status: str = "OPEN"


class LineageCreate(BaseModel):
    parent_asset_id: str
    child_asset_id: str
    relationship_type: str


class PreflightRequest(BaseModel):
    project_id: str
    destination_platform: Optional[str] = None
    jurisdiction: Optional[str] = None


# Rights holders
@router.post("/rights-holders")
def create_rh(body: RightsHolderCreate, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    rh = create_rights_holder(db, workspace_id, body.holder_type, body.holder_name, body.contact_reference, body.verification_status)
    return {"id": str(rh.id)}


@router.get("/rights-holders")
def list_rh(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    items = db.query(RightsHolder).filter(RightsHolder.workspace_id == workspace_id).all()
    return [{"id": str(i.id), "holder_type": i.holder_type, "holder_name": i.holder_name, "verification_status": i.verification_status} for i in items]


# Rights
@router.get("/rights")
def list_rights_ep(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    ensure_seed(db, workspace_id)
    return list_rights(db, workspace_id)


@router.post("/rights")
def create_rights_ep(body: RightsCreate, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    ensure_seed(db, workspace_id)
    return create_rights(db, workspace_id, body.dict())


@router.get("/rights/{rid}")
def get_rights_ep(rid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    r = get_rights(db, rid, workspace_id)
    if not r:
        raise HTTPException(status_code=404, detail="not found")
    return r


@router.patch("/rights/{rid}")
def patch_rights_ep(rid: str, body: dict, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    ok = patch_rights(db, rid, workspace_id, body)
    if not ok:
        raise HTTPException(status_code=404, detail="not found")
    return {"ok": True}


# Permissions
@router.get("/assets/{aid}/permissions")
def list_perms(aid: str, db: Session = Depends(get_db)):
    return list_permissions(db, aid)


@router.post("/assets/{aid}/permissions")
def create_perm(aid: str, body: PermissionCreate, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    return create_permission(db, aid, body.dict())


@router.delete("/permissions/{pid}")
def del_perm(pid: str, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    ok = revoke_permission(db, pid)
    if not ok:
        raise HTTPException(status_code=404, detail="not found")
    return {"ok": True}


# Consent
@router.get("/consent")
def list_consent_ep(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    ensure_seed(db, workspace_id)
    return list_consent(db, workspace_id)


@router.post("/consent")
def create_consent_ep(body: ConsentCreate, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    ensure_seed(db, workspace_id)
    return create_consent(db, workspace_id, body.dict())


@router.patch("/consent/{cid}")
def patch_consent_ep(cid: str, body: dict, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    ok = patch_consent(db, cid, workspace_id, body)
    if not ok:
        raise HTTPException(status_code=404, detail="not found")
    return {"ok": True}


@router.post("/consent/{cid}/revoke")
def revoke_consent_ep(cid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    ok = revoke_consent(db, cid, workspace_id)
    if not ok:
        raise HTTPException(status_code=404, detail="not found")
    return {"ok": True}


# Policies
@router.get("/policies")
def list_policies_ep(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    ensure_seed(db, workspace_id)
    return list_policies(db)


@router.post("/policies")
def create_policy_ep(body: PolicyCreate, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    return create_policy(db, body.dict())


@router.patch("/policies/{pid}")
def patch_policy_ep(pid: str, body: dict, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    ok = patch_policy(db, pid, body)
    if not ok:
        raise HTTPException(status_code=404, detail="not found")
    return {"ok": True}


@router.post("/policies/refresh")
def refresh_policies(db: Session = Depends(get_db), current_user=Depends(require_boss)):
    # placeholder: no scraping; mark needs review
    return {"status": "NO_AUTO_REFRESH", "message": "Manual review required"}


# Assessments
@router.post("/assessments")
def create_assessment_ep(body: AssessmentCreate, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    ensure_seed(db, workspace_id)
    a = create_assessment(db, workspace_id, body.dict())
    return {"id": str(a.id)}


@router.get("/assessments/{aid}")
def get_assessment_ep(aid: str, db: Session = Depends(get_db)):
    a = db.query(ComplianceAssessment).filter(ComplianceAssessment.id == aid).first()
    if not a:
        raise HTTPException(status_code=404, detail="not found")
    findings = db.query(ComplianceFinding).filter(ComplianceFinding.assessment_id == a.id).all()
    return {"id": str(a.id), "status": a.assessment_status, "project_id": a.project_id, "asset_id": a.asset_id,
            "destination_platform": a.destination_platform, "jurisdiction": a.jurisdiction,
            "findings": [{"id": str(f.id), "rule_code": f.rule_code, "severity": f.severity, "status": f.status, "reason": f.reason} for f in findings]}


@router.get("/projects/{pid}/assessment")
def project_assessment(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    items = db.query(ComplianceAssessment).filter(ComplianceAssessment.workspace_id == workspace_id, ComplianceAssessment.project_id == pid).order_by(ComplianceAssessment.assessed_at.desc()).all()
    if not items:
        return {"status": "NOT_ASSESSED"}
    a = items[0]
    findings = db.query(ComplianceFinding).filter(ComplianceFinding.assessment_id == a.id).all()
    return {"id": str(a.id), "status": a.assessment_status, "findings": [{"id": str(f.id), "rule_code": f.rule_code, "severity": f.severity, "status": f.status, "reason": f.reason} for f in findings]}


# Disclosure
@router.get("/disclosure/{asset_id}")
def list_disclosure_ep(asset_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    ensure_seed(db, workspace_id)
    return list_disclosure(db, asset_id, workspace_id)


@router.post("/disclosure/assess")
def assess_disclosure_ep(body: DisclosureAssess, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    cls = assess_disclosure(body.dict())
    # create record
    dr = create_disclosure(db, workspace_id, {"asset_id": body.asset_id, "disclosure_type": "AI_DISCLOSURE",
                                            "classification": cls, "manual_action_required": "true" if cls in ("DISCLOSURE_REQUIRED","PLATFORM_LABEL_REQUIRED") else "false"})
    return {"classification": cls, "record_id": dr["id"]}


@router.patch("/disclosure/{did}")
def patch_disclosure_ep(did: str, body: dict, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    dr = db.query(DisclosureRecord).filter(DisclosureRecord.id == did, DisclosureRecord.workspace_id == workspace_id).first()
    if not dr:
        raise HTTPException(status_code=404, detail="not found")
    for k, v in body.items():
        if hasattr(dr, k):
            setattr(dr, k, v)
    db.commit()
    return {"ok": True}


# Originality
@router.post("/originality/assess")
def originality_assess_ep(body: OriginalityAssess, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    return create_similarity(db, workspace_id, body.dict())


@router.get("/originality/{sid}")
def originality_get_ep(sid: str, db: Session = Depends(get_db)):
    sa = db.query(SimilarityAssessment).filter(SimilarityAssessment.id == sid).first()
    if not sa:
        raise HTTPException(status_code=404, detail="not found")
    return {"id": str(sa.id), "source_asset_id": sa.source_asset_id, "compared_asset_id": sa.compared_asset_id,
            "similarity_type": sa.similarity_type, "score": sa.score, "assessment_status": sa.assessment_status}


# Passports
@router.post("/passports/generate")
def gen_passport_ep(body: PassportGenerate, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    return generate_passport(db, workspace_id, body.dict())


@router.get("/passports/{pid}")
def get_passport_ep(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    r = get_passport(db, pid, workspace_id)
    if not r:
        raise HTTPException(status_code=404, detail="not found")
    return r


@router.get("/passports/{pid}/verify")
def verify_passport_ep(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return verify_passport(db, pid, workspace_id)


@router.get("/passports/{pid}/export")
def export_passport_ep(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    r = get_passport(db, pid, workspace_id)
    if not r:
        raise HTTPException(status_code=404, detail="not found")
    return r


# Reviews
@router.get("/reviews")
def list_reviews_ep(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    ensure_seed(db, workspace_id)
    return list_reviews(db, workspace_id)


@router.post("/reviews")
def create_review_ep(body: ReviewCreate, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    ensure_seed(db, workspace_id)
    return create_review(db, workspace_id, body.dict())


@router.patch("/reviews/{rid}")
def patch_review_ep(rid: str, body: dict, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    ok = patch_review(db, rid, workspace_id, body)
    if not ok:
        raise HTTPException(status_code=404, detail="not found")
    return {"ok": True}


# Lineage
@router.post("/lineage")
def create_lineage_ep(body: LineageCreate, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    return create_lineage(db, body.parent_asset_id, body.child_asset_id, body.relationship_type)


@router.get("/lineage/{asset_id}")
def get_lineage_ep(asset_id: str, db: Session = Depends(get_db)):
    return get_lineage(db, asset_id)


# Overrides
@router.post("/overrides")
def create_override(body: dict, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    fo = db.query(ComplianceFinding).filter(ComplianceFinding.id == body["finding_id"]).first()
    if not fo:
        raise HTTPException(status_code=404, detail="not found")
    # hard restrictions not overridable: check rule? We'll allow only if finding's rule overridable. Simpler: block HIGH
    if fo.severity == "HIGH":
        raise HTTPException(status_code=403, detail="Hard restriction cannot be overridden")
    o = ComplianceOverride(id=new_uuid(), finding_id=fo.id, requested_by=body.get("requested_by"),
                           approved_by=body.get("approved_by"), reason=body.get("reason"), decision=body.get("decision", "APPROVED"))
    db.add(o); db.commit(); db.refresh(o)
    fo.status = "RESOLVED" if body.get("decision") == "APPROVED" else fo.status
    db.commit()
    return {"id": str(o.id)}


# Preflight / readiness
@router.post("/projects/{pid}/preflight")
def preflight_ep(pid: str, body: PreflightRequest, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    ensure_seed(db, workspace_id)
    assessment, findings = preflight(db, workspace_id, pid, body.destination_platform, body.jurisdiction)
    return {"assessment_id": str(assessment.id), "status": assessment.assessment_status, "findings": len(findings)}


@router.get("/projects/{pid}/readiness")
def readiness_ep(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    ensure_seed(db, workspace_id)
    return readiness(db, workspace_id, pid)


# Dashboard metrics
@router.get("/dashboard")
def dashboard_ep(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    ensure_seed(db, workspace_id)
    rights = db.query(AssetRightsRecord).filter(AssetRightsRecord.workspace_id == workspace_id).all()
    reviews = db.query(LegalReviewCase).filter(LegalReviewCase.workspace_id == workspace_id).all()
    findings = db.query(ComplianceFinding).join(ComplianceAssessment).filter(ComplianceAssessment.workspace_id == workspace_id).all()
    passports = db.query(ContentPassport).filter(ContentPassport.workspace_id == workspace_id).all()
    return {
        "rights_total": len(rights),
        "rights_pending": len([r for r in rights if r.status in ("PENDING_REVIEW", "UNKNOWN")]),
        "reviews_open": len([r for r in reviews if r.status == "OPEN"]),
        "findings_open": len([f for f in findings if f.status == "OPEN"]),
        "passports": len(passports),
    }
