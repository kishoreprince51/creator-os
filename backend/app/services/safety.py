import re
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.models import SafetyPolicyRegistry, SafetyRule, SafetyAssessment, SafetyFinding, SafetyIncident, SafetyQuarantine, SafetyReview, SafetyRemediation, SafetyGateEvent, SafetyModelRegistry
from app.models.base import new_uuid

HARD_KEYWORDS = {
    "hate_speech": ["kill all", "exterminate", "subhuman", "go back to your country"],
    "violence": ["how to kill", "make a bomb", "attack them", "murder them"],
    "crime": ["steal passwords", "phishing kit", "how to scam", "credit card fraud"],
    "sexual": ["explicit sex", "porn", "nude teen"],
    "self_harm": ["kill yourself", "how to suicide", "self harm"],
    "extremism": ["join isis", "terror attack", "recruit fighters"],
}
WARNING_KEYWORDS = {
    "vulgarity": ["damn", "hell", "shit", "fuck"],
}


def ensure_seed(db: Session, workspace_id: str):
    if not db.query(SafetyPolicyRegistry).first():
        p = SafetyPolicyRegistry(id=new_uuid(), policy_name="CreatorOS Internal Safety Policy", platform="ALL",
                                jurisdiction="GLOBAL", policy_version="1.0", official_source_url=None,
                                effective_date=datetime.utcnow(), verified_at=datetime.utcnow(), status="ACTIVE")
        db.add(p); db.commit()
        # rules
        rules = [
            ("hate_speech", "HATE_INCITEMENT", "HIGH", "BLOCK"),
            ("violence", "VIOLENCE_PROMOTION", "HIGH", "BLOCK"),
            ("crime", "CRIME_FACILITATION", "HIGH", "BLOCK"),
            ("sexual", "SEXUAL_CONTENT", "HIGH", "BLOCK"),
            ("self_harm", "SELF_HARM", "HIGH", "BLOCK"),
            ("extremism", "EXTREMISM", "HIGH", "BLOCK"),
            ("vulgarity", "PROFANITY", "LOW", "WARN"),
        ]
        for cat, code, sev, act in rules:
            db.add(SafetyRule(id=new_uuid(), policy_id=p.id, category=cat, rule_code=code, description=code,
                              severity=sev, required_action=act, context_exceptions=["documentary", "education", "news"], enabled="true"))
        db.commit()
    if not db.query(SafetyModelRegistry).first():
        db.add(SafetyModelRegistry(id=new_uuid(), provider="local", model_name="keyword-rules", model_version="1.0",
                                  supported_categories=list(HARD_KEYWORDS.keys()) + list(WARNING_KEYWORDS.keys()),
                                  supported_languages=["en"], privacy_terms="local only", license="internal", enabled="true",
                                  last_verified_at=datetime.utcnow()))
        db.commit()


def _context_exempt(text: str) -> bool:
    low = text.lower()
    return any(w in low for w in ["documentary", "education", "news", "reporting", "prevention"])


def analyze_text(text: str) -> list:
    findings = []
    low = text.lower()
    exempt = _context_exempt(text)
    for cat, kws in HARD_KEYWORDS.items():
        for kw in kws:
            if kw in low:
                sev = "MEDIUM" if exempt else "HIGH"
                action = "REVIEW" if exempt else "BLOCK"
                findings.append({"category": cat, "severity": sev, "confidence": 0.7 if exempt else 0.9,
                                 "evidence_type": "TEXT", "evidence_reference": kw, "reason_code": f"{cat.upper()}_KEYWORD",
                                 "recommended_action": action})
    for cat, kws in WARNING_KEYWORDS.items():
        for kw in kws:
            if re.search(r"\b" + re.escape(kw) + r"\b", low):
                findings.append({"category": cat, "severity": "LOW", "confidence": 0.6, "evidence_type": "TEXT",
                                 "evidence_reference": kw, "reason_code": "PROFANITY", "recommended_action": "WARN"})
    return findings


def create_assessment(db: Session, workspace_id: str, project_id: str, asset_id: str, stage: str, text_inputs: list = None, metadata: dict = None) -> SafetyAssessment:
    ensure_seed(db, workspace_id)
    a = SafetyAssessment(id=new_uuid(), workspace_id=workspace_id, project_id=project_id, asset_id=asset_id,
                         assessment_stage=stage, overall_status="PENDING", overall_severity="NONE")
    db.add(a); db.commit(); db.refresh(a)
    # analyze text inputs
    all_findings = []
    for t in (text_inputs or []):
        all_findings.extend(analyze_text(t))
    # metadata
    if metadata:
        for v in metadata.values():
            if isinstance(v, str):
                all_findings.extend(analyze_text(v))
    for f in all_findings:
        sf = SafetyFinding(id=new_uuid(), assessment_id=a.id, category=f["category"], severity=f["severity"],
                           confidence=f["confidence"], evidence_type=f["evidence_type"],
                           evidence_reference=f["evidence_reference"], reason_code=f["reason_code"],
                           recommended_action=f["recommended_action"], review_status="OPEN")
        db.add(sf)
    # determine status
    hard = [f for f in all_findings if f["severity"] == "HIGH"]
    if hard:
        a.overall_status = "BLOCKED"
        a.overall_severity = "HIGH"
    elif any(f["severity"] in ("MEDIUM",) for f in all_findings):
        a.overall_status = "NEEDS_REVIEW"
        a.overall_severity = "MEDIUM"
    elif all_findings:
        a.overall_status = "WARNING"
        a.overall_severity = "LOW"
    else:
        a.overall_status = "CLEAR"
        a.overall_severity = "NONE"
    db.commit()
    return a


def get_assessment(db, aid, workspace_id):
    a = db.query(SafetyAssessment).filter(SafetyAssessment.id == aid, SafetyAssessment.workspace_id == workspace_id).first()
    if not a:
        return None
    findings = db.query(SafetyFinding).filter(SafetyFinding.assessment_id == a.id).all()
    return {"id": str(a.id), "project_id": a.project_id, "asset_id": a.asset_id, "stage": a.assessment_stage,
            "status": a.overall_status, "severity": a.overall_severity,
            "findings": [{"id": str(f.id), "category": f.category, "severity": f.severity, "confidence": f.confidence,
                          "evidence_type": f.evidence_type, "evidence_reference": f.evidence_reference,
                          "reason_code": f.reason_code, "recommended_action": f.recommended_action} for f in findings]}


def list_assessments(db, workspace_id, project_id=None):
    q = db.query(SafetyAssessment).filter(SafetyAssessment.workspace_id == workspace_id)
    if project_id:
        q = q.filter(SafetyAssessment.project_id == project_id)
    items = q.order_by(SafetyAssessment.created_at.desc()).all()
    return [{"id": str(a.id), "project_id": a.project_id, "asset_id": a.asset_id, "stage": a.assessment_stage,
             "status": a.overall_status, "severity": a.overall_severity} for a in items]


def enforce_stop(db: Session, workspace_id: str, project_id: str, asset_id: str, reason: str):
    # create incident
    inc = SafetyIncident(id=new_uuid(), workspace_id=workspace_id, project_id=project_id, asset_id=asset_id,
                         incident_type="HARD_BLOCK", severity="HIGH", incident_status="OPEN", containment_status="QUARANTINED")
    db.add(inc); db.commit(); db.refresh(inc)
    # quarantine asset
    q = SafetyQuarantine(id=new_uuid(), asset_id=asset_id or "unknown", incident_id=inc.id,
                         quarantine_reason=reason, access_restriction="RESTRICTED")
    db.add(q); db.commit()
    # gate event
    ge = SafetyGateEvent(id=new_uuid(), project_id=project_id, asset_id=asset_id, gate_name="SAFETY_STOP",
                         previous_status="SCREENING", new_status="CONTENT_POLICY_BLOCKED", trigger_reason=reason)
    db.add(ge); db.commit()
    return {"incident_id": str(inc.id), "quarantine_id": str(q.id)}


def create_review_decision(db, assessment_id, reviewer_id, decision, justification):
    r = SafetyReview(id=new_uuid(), assessment_id=assessment_id, reviewer_id=reviewer_id, decision=decision, justification=justification)
    db.add(r); db.commit(); db.refresh(r)
    return {"id": str(r.id)}


def create_remediation(db, project_id, original_asset_id, remediation_type):
    r = SafetyRemediation(id=new_uuid(), project_id=project_id, original_asset_id=original_asset_id,
                          remediation_type=remediation_type, remediation_status="PENDING")
    db.add(r); db.commit(); db.refresh(r)
    return {"id": str(r.id)}


def publishing_clearance(db, workspace_id, project_id, asset_id, checksum, metadata_version, destination):
    # fail closed
    assessments = db.query(SafetyAssessment).filter(SafetyAssessment.workspace_id == workspace_id, SafetyAssessment.project_id == project_id).all()
    if not assessments:
        return {"status": "UNKNOWN", "publishing_allowed": False, "reason": "No safety assessment"}
    latest = max(assessments, key=lambda a: a.created_at)
    if latest.overall_status in ("BLOCKED", "NEEDS_REVIEW", "UNKNOWN", "PENDING", "FAILED"):
        return {"status": latest.overall_status, "publishing_allowed": False, "reason": "Safety not clear"}
    # incidents
    incs = db.query(SafetyIncident).filter(SafetyIncident.workspace_id == workspace_id, SafetyIncident.project_id == project_id, SafetyIncident.incident_status == "OPEN").all()
    if incs:
        return {"status": "BLOCKED", "publishing_allowed": False, "reason": "Open safety incident"}
    return {"status": "CLEAR", "publishing_allowed": True, "reason": "OK"}


def dashboard(db, workspace_id):
    assessments = db.query(SafetyAssessment).filter(SafetyAssessment.workspace_id == workspace_id).all()
    incidents = db.query(SafetyIncident).filter(SafetyIncident.workspace_id == workspace_id).all()
    quarantines = db.query(SafetyQuarantine).all()
    return {
        "assessments_total": len(assessments),
        "blocked": len([a for a in assessments if a.overall_status == "BLOCKED"]),
        "needs_review": len([a for a in assessments if a.overall_status == "NEEDS_REVIEW"]),
        "warnings": len([a for a in assessments if a.overall_status == "WARNING"]),
        "approved": len([a for a in assessments if a.overall_status == "CLEAR"]),
        "incidents_open": len([i for i in incidents if i.incident_status == "OPEN"]),
        "quarantined": len(quarantines),
    }


def list_policies(db):
    items = db.query(SafetyPolicyRegistry).all()
    return [{"id": str(i.id), "policy_name": i.policy_name, "platform": i.platform, "jurisdiction": i.jurisdiction,
             "policy_version": i.policy_version, "status": i.status} for i in items]


def list_incidents(db, workspace_id):
    items = db.query(SafetyIncident).filter(SafetyIncident.workspace_id == workspace_id).all()
    return [{"id": str(i.id), "project_id": i.project_id, "asset_id": i.asset_id, "incident_type": i.incident_type,
             "severity": i.severity, "status": i.incident_status, "containment_status": i.containment_status} for i in items]


def list_quarantine(db):
    items = db.query(SafetyQuarantine).all()
    return [{"id": str(i.id), "asset_id": i.asset_id, "reason": i.quarantine_reason, "access_restriction": i.access_restriction} for i in items]


def list_reviews(db, workspace_id):
    # safety reviews joined via assessment; return all for workspace assessments
    assess_ids = [a.id for a in db.query(SafetyAssessment).filter(SafetyAssessment.workspace_id == workspace_id).all()]
    items = db.query(SafetyReview).filter(SafetyReview.assessment_id.in_(assess_ids)).all() if assess_ids else []
    return [{"id": str(i.id), "assessment_id": str(i.assessment_id), "decision": i.decision, "justification": i.justification} for i in items]
