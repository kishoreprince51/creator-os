from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List, Any
from datetime import datetime

from app.database import get_db
from app.deps import get_workspace_id, require_boss
from app.models import *
from app.services.script_intelligence import *

router = APIRouter(prefix="/scripts", tags=["script-intelligence"])


class BriefCreate(BaseModel):
    project_id: Optional[str] = None
    content_mode: str = "FACTUAL_EDUCATIONAL"
    topic: str
    audience: Optional[str] = None
    intent: Optional[str] = None
    target_platform: Optional[str] = None
    language: str = "en"
    region: Optional[str] = None
    duration_target: Optional[int] = None
    tone: Optional[str] = None
    format: Optional[str] = None
    requirements: Optional[dict] = None
    exclusions: Optional[dict] = None


class ResearchPlanCreate(BaseModel):
    research_questions: Optional[List[str]] = None
    source_requirements: Optional[dict] = None
    freshness_requirements: Optional[dict] = None


class SourceCreate(BaseModel):
    research_run_id: Optional[str] = None
    source_title: Optional[str] = None
    source_url: Optional[str] = None
    publisher: Optional[str] = None
    author: Optional[str] = None
    publication_date: Optional[datetime] = None
    updated_date: Optional[datetime] = None
    source_type: str = "UNKNOWN"
    source_quality: str = "UNKNOWN"
    licensing_status: str = "UNKNOWN"
    verification_status: str = "UNVERIFIED"


class EvidenceCreate(BaseModel):
    evidence_text_reference: Optional[str] = None
    source_location: Optional[str] = None
    evidence_type: Optional[str] = None
    strength: str = "UNKNOWN"
    limitations: Optional[str] = None
    retrieval_metadata: Optional[dict] = None


class ClaimCreate(BaseModel):
    project_id: Optional[str] = None
    claim_text: str
    claim_type: str = "FACT"
    time_sensitivity: str = "STABLE"
    verification_status: str = "UNVERIFIED"
    evidence_strength: str = "UNKNOWN"
    limitations: Optional[str] = None


class ScriptCreate(BaseModel):
    project_id: Optional[str] = None
    brief_id: Optional[str] = None
    script_content: Optional[str] = None
    outline: Optional[dict] = None
    language: str = "en"
    model_metadata: Optional[dict] = None
    status: str = "DRAFT"
    parent_version_id: Optional[str] = None
    changes: Optional[dict] = None
    changed_by: Optional[str] = None
    revision_reason: Optional[str] = None


class SceneCreate(BaseModel):
    scene_number: int
    narration: Optional[str] = None
    dialogue: Optional[str] = None
    visual_direction: Optional[str] = None
    duration: Optional[float] = None
    scene_metadata: Optional[dict] = None


class FactCheckCreate(BaseModel):
    script_version: Optional[int] = None
    model_id: Optional[str] = None
    provider_id: Optional[str] = None
    status: str = "PENDING"
    summary: Optional[dict] = None


class FactFindingCreate(BaseModel):
    claim_id: Optional[str] = None
    finding_type: str
    severity: str
    explanation: Optional[str] = None
    supporting_evidence: Optional[dict] = None
    recommended_correction: Optional[str] = None


class EditorialCreate(BaseModel):
    script_version: Optional[int] = None
    evaluation_metrics: Optional[dict] = None
    limitations: Optional[str] = None
    reviewer: Optional[str] = None


class ApprovalCreate(BaseModel):
    script_version: Optional[int] = None
    reviewer_id: Optional[str] = None
    approval_status: str
    comments: Optional[str] = None


# Briefs
@router.post("/briefs")
def create_brief_ep(body: BriefCreate, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    b = create_brief(db, workspace_id, body.dict())
    return {"id": str(b.id)}


@router.get("/briefs")
def list_briefs_ep(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return list_briefs(db, workspace_id)


@router.get("/briefs/{bid}")
def get_brief_ep(bid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    r = get_brief(db, bid, workspace_id)
    if not r:
        raise HTTPException(status_code=404, detail="not found")
    return r


@router.patch("/briefs/{bid}")
def patch_brief_ep(bid: str, body: dict, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    b = db.query(CreativeBrief).filter(CreativeBrief.id == bid, CreativeBrief.workspace_id == workspace_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="not found")
    for k, v in body.items():
        if hasattr(b, k):
            setattr(b, k, v)
    db.commit()
    return {"ok": True}


# Research
@router.post("/{sid}/research-plan")
def research_plan_ep(sid: str, body: ResearchPlanCreate, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    # sid is brief id? We'll treat as brief id
    rp = create_research_plan(db, sid, body.dict())
    return {"id": str(rp.id)}


@router.post("/{sid}/research")
def research_ep(sid: str, body: dict, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    # add source
    s = add_source(db, workspace_id, body)
    return {"source_id": str(s.id)}


@router.get("/{sid}/sources")
def sources_ep(sid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return list_sources(db, workspace_id)


@router.get("/{sid}/evidence")
def evidence_ep(sid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    # list evidence for all sources in workspace
    sources = db.query(ScriptSource).filter(ScriptSource.workspace_id == workspace_id).all()
    out = []
    for s in sources:
        evs = db.query(EvidenceRecord).filter(EvidenceRecord.source_id == s.id).all()
        out.extend([{"id": str(e.id), "source_id": str(s.id), "strength": e.strength} for e in evs])
    return out


# Claims
@router.post("/{sid}/claims/extract")
def extract_claims_ep(sid: str, body: dict, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    c = add_claim(db, workspace_id, body)
    return {"id": str(c.id)}


@router.get("/{sid}/claims")
def list_claims_ep(sid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return list_claims(db, workspace_id)


@router.get("/claims/{claim_id}")
def get_claim_ep(claim_id: str, db: Session = Depends(get_db)):
    c = db.query(ResearchClaim).filter(ResearchClaim.id == claim_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="not found")
    return {"id": str(c.id), "claim_text": c.claim_text, "verification_status": c.verification_status}


@router.post("/claims/{claim_id}/verify")
def verify_claim_ep(claim_id: str, body: dict, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    c = db.query(ResearchClaim).filter(ResearchClaim.id == claim_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="not found")
    c.verification_status = body.get("verification_status", c.verification_status)
    c.evidence_strength = body.get("evidence_strength", c.evidence_strength)
    db.commit()
    return {"ok": True}


# Scripts
@router.post("/{sid}/outline")
def outline_ep(sid: str, body: dict, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    # sid is brief id? create script with outline
    s = create_script(db, workspace_id, {"brief_id": sid, "outline": body.get("outline"), "script_content": body.get("script_content")})
    return {"id": str(s.id)}


@router.post("/{sid}/generate")
def generate_ep(sid: str, body: ScriptCreate, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    data = body.dict()
    data["brief_id"] = sid
    s = create_script(db, workspace_id, data)
    return {"id": str(s.id), "version": s.script_version}


@router.get("/{sid}/versions")
def versions_ep(sid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return list_scripts(db, workspace_id)


@router.get("/{sid}/versions/{version}")
def version_ep(sid: str, version: int, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    # find script with that version
    items = db.query(ScriptDocument).filter(ScriptDocument.workspace_id == workspace_id, ScriptDocument.script_version == version).all()
    if not items:
        raise HTTPException(status_code=404, detail="not found")
    return get_script(db, str(items[0].id), workspace_id)


@router.patch("/{sid}/versions/{version}")
def patch_version_ep(sid: str, version: int, body: dict, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    items = db.query(ScriptDocument).filter(ScriptDocument.workspace_id == workspace_id, ScriptDocument.script_version == version).all()
    if not items:
        raise HTTPException(status_code=404, detail="not found")
    s = items[0]
    for k, v in body.items():
        if hasattr(s, k):
            setattr(s, k, v)
    db.commit()
    return {"ok": True}


# Scenes
@router.post("/{sid}/scenes")
def add_scene_ep(sid: str, body: SceneCreate, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    # sid is script id
    sc = add_scene(db, sid, body.dict())
    return {"id": str(sc.id)}


@router.post("/scenes/{scene_id}/claims")
def link_scene_claim_ep(scene_id: str, body: dict, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    l = link_scene_claim(db, scene_id, body["claim_id"])
    return {"id": str(l.id)}


# Fact check
@router.post("/{sid}/fact-check")
def fact_check_ep(sid: str, body: FactCheckCreate, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    r = create_fact_check_run(db, sid, body.dict())
    return {"id": str(r.id)}


@router.get("/{sid}/fact-check")
def get_fact_check_ep(sid: str, db: Session = Depends(get_db)):
    runs = db.query(FactCheckRun).filter(FactCheckRun.script_id == sid).all()
    out = []
    for r in runs:
        findings = db.query(FactCheckFinding).filter(FactCheckFinding.fact_check_run_id == r.id).all()
        out.append({"id": str(r.id), "status": r.status, "findings": [{"id": str(f.id), "finding_type": f.finding_type, "severity": f.severity} for f in findings]})
    return out


@router.get("/fact-check/{run_id}")
def get_fact_run(run_id: str, db: Session = Depends(get_db)):
    r = db.query(FactCheckRun).filter(FactCheckRun.id == run_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="not found")
    findings = db.query(FactCheckFinding).filter(FactCheckFinding.fact_check_run_id == r.id).all()
    return {"id": str(r.id), "status": r.status, "findings": [{"id": str(f.id), "finding_type": f.finding_type, "severity": f.severity} for f in findings]}


@router.post("/fact-check/{run_id}/findings")
def add_finding_ep(run_id: str, body: FactFindingCreate, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    f = add_fact_finding(db, run_id, body.dict())
    return {"id": str(f.id)}


# Editorial
@router.post("/{sid}/evaluate")
def evaluate_ep(sid: str, body: EditorialCreate, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    e = create_editorial_evaluation(db, sid, body.dict())
    return {"id": str(e.id)}


@router.get("/{sid}/evaluation")
def get_evaluation_ep(sid: str, db: Session = Depends(get_db)):
    items = db.query(EditorialEvaluation).filter(EditorialEvaluation.script_id == sid).all()
    return [{"id": str(i.id), "metrics": i.evaluation_metrics} for i in items]


# Approvals
@router.post("/{sid}/approve")
def approve_ep(sid: str, body: ApprovalCreate, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    a = create_approval(db, sid, body.dict())
    return {"id": str(a.id)}


@router.post("/{sid}/request-changes")
def request_changes_ep(sid: str, body: dict, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    s = db.query(ScriptDocument).filter(ScriptDocument.id == sid).first()
    if not s:
        raise HTTPException(status_code=404, detail="not found")
    s.status = "CHANGES_REQUESTED"
    db.commit()
    return {"status": s.status}


@router.post("/{sid}/storyboard-handover")
def handover_ep(sid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    r = storyboard_handover(db, sid, workspace_id)
    if not r:
        raise HTTPException(status_code=404, detail="not found")
    return r


@router.get("/{sid}/readiness")
def readiness_ep(sid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return readiness(db, sid, workspace_id)


# Sources/evidence
@router.post("/sources")
def create_source_ep(body: SourceCreate, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    s = add_source(db, workspace_id, body.dict())
    return {"id": str(s.id)}


@router.post("/sources/{source_id}/evidence")
def create_evidence_ep(source_id: str, body: EvidenceCreate, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    e = add_evidence(db, source_id, body.dict())
    return {"id": str(e.id)}


@router.post("/claims")
def create_claim_ep(body: ClaimCreate, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    c = add_claim(db, workspace_id, body.dict())
    return {"id": str(c.id)}


@router.post("/claims/{claim_id}/evidence")
def link_claim_ep(claim_id: str, body: dict, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    l = link_claim_evidence(db, claim_id, body["evidence_id"], body.get("relationship_type", "SUPPORTS"), body.get("support_strength", "UNKNOWN"), body.get("reviewer_notes"))
    return {"id": str(l.id)}
