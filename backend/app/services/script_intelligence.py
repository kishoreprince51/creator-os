from datetime import datetime
from sqlalchemy.orm import Session
from app.models import CreativeBrief, ResearchPlan, ScriptSource, EvidenceRecord, ResearchClaim, ClaimEvidenceLink, ClaimConflict, ScriptDocument, ScriptScene, ScriptSceneClaim, ScriptCitation, FactCheckRun, FactCheckFinding, EditorialEvaluation, ScriptApproval, ScriptRevisionHistory
from app.models.base import new_uuid


def create_brief(db: Session, workspace_id: str, data):
    b = CreativeBrief(id=new_uuid(), workspace_id=workspace_id, project_id=data.get("project_id"),
                      content_mode=data.get("content_mode", "FACTUAL_EDUCATIONAL"), topic=data["topic"],
                      audience=data.get("audience"), intent=data.get("intent"), target_platform=data.get("target_platform"),
                      language=data.get("language", "en"), region=data.get("region"), duration_target=data.get("duration_target"),
                      tone=data.get("tone"), format=data.get("format"), requirements=data.get("requirements"),
                      exclusions=data.get("exclusions"), status="DRAFT")
    db.add(b); db.commit(); db.refresh(b)
    return b


def list_briefs(db, workspace_id):
    items = db.query(CreativeBrief).filter(CreativeBrief.workspace_id == workspace_id).all()
    return [{"id": str(i.id), "topic": i.topic, "content_mode": i.content_mode, "status": i.status} for i in items]


def get_brief(db, bid, workspace_id):
    b = db.query(CreativeBrief).filter(CreativeBrief.id == bid, CreativeBrief.workspace_id == workspace_id).first()
    if not b:
        return None
    return {"id": str(b.id), "topic": b.topic, "content_mode": b.content_mode, "status": b.status, "language": b.language}


def create_research_plan(db, brief_id, data):
    rp = ResearchPlan(id=new_uuid(), brief_id=brief_id, research_questions=data.get("research_questions"),
                      source_requirements=data.get("source_requirements"), freshness_requirements=data.get("freshness_requirements"),
                      status="PLANNED")
    db.add(rp); db.commit(); db.refresh(rp)
    return rp


def add_source(db, workspace_id, data):
    s = ScriptSource(id=new_uuid(), workspace_id=workspace_id, research_run_id=data.get("research_run_id"),
                     source_title=data.get("source_title"), source_url=data.get("source_url"),
                     publisher=data.get("publisher"), author=data.get("author"),
                     publication_date=data.get("publication_date"), updated_date=data.get("updated_date"),
                     source_type=data.get("source_type", "UNKNOWN"), source_quality=data.get("source_quality", "UNKNOWN"),
                     licensing_status=data.get("licensing_status", "UNKNOWN"), verification_status=data.get("verification_status", "UNVERIFIED"))
    db.add(s); db.commit(); db.refresh(s)
    return s


def list_sources(db, workspace_id):
    items = db.query(ScriptSource).filter(ScriptSource.workspace_id == workspace_id).all()
    return [{"id": str(i.id), "title": i.source_title, "url": i.source_url, "type": i.source_type,
             "verification_status": i.verification_status} for i in items]


def add_evidence(db, source_id, data):
    e = EvidenceRecord(id=new_uuid(), source_id=source_id, evidence_text_reference=data.get("evidence_text_reference"),
                       source_location=data.get("source_location"), evidence_type=data.get("evidence_type"),
                       strength=data.get("strength", "UNKNOWN"), limitations=data.get("limitations"),
                       retrieval_metadata=data.get("retrieval_metadata"))
    db.add(e); db.commit(); db.refresh(e)
    return e


def add_claim(db, workspace_id, data):
    c = ResearchClaim(id=new_uuid(), workspace_id=workspace_id, project_id=data.get("project_id"),
                      claim_text=data["claim_text"], claim_type=data.get("claim_type", "FACT"),
                      time_sensitivity=data.get("time_sensitivity", "STABLE"),
                      verification_status=data.get("verification_status", "UNVERIFIED"),
                      evidence_strength=data.get("evidence_strength", "UNKNOWN"), limitations=data.get("limitations"))
    db.add(c); db.commit(); db.refresh(c)
    return c


def list_claims(db, workspace_id, project_id=None):
    q = db.query(ResearchClaim).filter(ResearchClaim.workspace_id == workspace_id)
    if project_id:
        q = q.filter(ResearchClaim.project_id == project_id)
    items = q.all()
    return [{"id": str(i.id), "claim_text": i.claim_text, "claim_type": i.claim_type,
             "verification_status": i.verification_status, "evidence_strength": i.evidence_strength} for i in items]


def link_claim_evidence(db, claim_id, evidence_id, relationship="SUPPORTS", support="UNKNOWN", notes=None):
    link = ClaimEvidenceLink(id=new_uuid(), claim_id=claim_id, evidence_id=evidence_id, relationship_type=relationship,
                            support_strength=support, reviewer_notes=notes)
    db.add(link); db.commit(); db.refresh(link)
    return link


def create_script(db, workspace_id, data):
    # version handling
    parent_id = data.get("parent_version_id")
    version = 1
    if parent_id:
        parent = db.query(ScriptDocument).filter(ScriptDocument.id == parent_id).first()
        if parent:
            version = (parent.script_version or 1) + 1
    s = ScriptDocument(id=new_uuid(), workspace_id=workspace_id, project_id=data.get("project_id"),
                       brief_id=data.get("brief_id"), script_version=version, parent_version_id=parent_id,
                       script_content=data.get("script_content"), outline=data.get("outline"),
                       language=data.get("language", "en"), model_metadata=data.get("model_metadata"),
                       status=data.get("status", "DRAFT"))
    db.add(s); db.commit(); db.refresh(s)
    # revision history
    if parent_id:
        db.add(ScriptRevisionHistory(id=new_uuid(), script_id=s.id, previous_version=parent.script_version if parent else None,
                                    new_version=version, changes=data.get("changes"), changed_by=data.get("changed_by"),
                                    revision_reason=data.get("revision_reason")))
        db.commit()
    return s


def list_scripts(db, workspace_id, project_id=None):
    q = db.query(ScriptDocument).filter(ScriptDocument.workspace_id == workspace_id)
    if project_id:
        q = q.filter(ScriptDocument.project_id == project_id)
    items = q.order_by(ScriptDocument.created_at.desc()).all()
    return [{"id": str(i.id), "project_id": i.project_id, "version": i.script_version, "status": i.status,
             "language": i.language} for i in items]


def get_script(db, sid, workspace_id):
    s = db.query(ScriptDocument).filter(ScriptDocument.id == sid, ScriptDocument.workspace_id == workspace_id).first()
    if not s:
        return None
    scenes = db.query(ScriptScene).filter(ScriptScene.script_id == s.id).all()
    return {"id": str(s.id), "project_id": s.project_id, "version": s.script_version, "status": s.status,
            "language": s.language, "script_content": s.script_content, "outline": s.outline,
            "scenes": [{"id": str(sc.id), "scene_number": sc.scene_number, "narration": sc.narration,
                        "visual_direction": sc.visual_direction, "duration": sc.duration} for sc in scenes]}


def add_scene(db, script_id, data):
    sc = ScriptScene(id=new_uuid(), script_id=script_id, scene_number=data["scene_number"],
                     narration=data.get("narration"), dialogue=data.get("dialogue"),
                     visual_direction=data.get("visual_direction"), duration=data.get("duration"),
                     scene_metadata=data.get("scene_metadata"))
    db.add(sc); db.commit(); db.refresh(sc)
    return sc


def link_scene_claim(db, scene_id, claim_id):
    l = ScriptSceneClaim(id=new_uuid(), scene_id=scene_id, claim_id=claim_id)
    db.add(l); db.commit(); db.refresh(l)
    return l


def create_fact_check_run(db, script_id, data):
    r = FactCheckRun(id=new_uuid(), script_id=script_id, script_version=data.get("script_version"),
                     model_id=data.get("model_id"), provider_id=data.get("provider_id"),
                     status=data.get("status", "PENDING"), summary=data.get("summary"))
    db.add(r); db.commit(); db.refresh(r)
    return r


def add_fact_finding(db, run_id, data):
    f = FactCheckFinding(id=new_uuid(), fact_check_run_id=run_id, claim_id=data.get("claim_id"),
                         finding_type=data["finding_type"], severity=data["severity"],
                         explanation=data.get("explanation"), supporting_evidence=data.get("supporting_evidence"),
                         recommended_correction=data.get("recommended_correction"))
    db.add(f); db.commit(); db.refresh(f)
    return f


def create_editorial_evaluation(db, script_id, data):
    e = EditorialEvaluation(id=new_uuid(), script_id=script_id, script_version=data.get("script_version"),
                            evaluation_metrics=data.get("evaluation_metrics"), limitations=data.get("limitations"),
                            reviewer=data.get("reviewer"))
    db.add(e); db.commit(); db.refresh(e)
    return e


def create_approval(db, script_id, data):
    a = ScriptApproval(id=new_uuid(), script_id=script_id, script_version=data.get("script_version"),
                       reviewer_id=data.get("reviewer_id"), approval_status=data["approval_status"],
                       comments=data.get("comments"))
    db.add(a); db.commit(); db.refresh(a)
    # update script status
    s = db.query(ScriptDocument).filter(ScriptDocument.id == script_id).first()
    if s and data["approval_status"] == "APPROVED":
        s.status = "APPROVED"
    elif s and data["approval_status"] == "REJECTED":
        s.status = "REJECTED"
    db.commit()
    return a


def storyboard_handover(db, script_id, workspace_id):
    s = db.query(ScriptDocument).filter(ScriptDocument.id == script_id, ScriptDocument.workspace_id == workspace_id).first()
    if not s:
        return None
    scenes = db.query(ScriptScene).filter(ScriptScene.script_id == s.id).all()
    claims = []
    for sc in scenes:
        links = db.query(ScriptSceneClaim).filter(ScriptSceneClaim.scene_id == sc.id).all()
        claims.extend([str(l.claim_id) for l in links])
    return {"script_id": str(s.id), "version": s.script_version, "status": s.status, "language": s.language,
            "script_content": s.script_content, "scenes": [{"scene_number": sc.scene_number, "narration": sc.narration,
            "visual_direction": sc.visual_direction, "duration": sc.duration} for sc in scenes],
            "claim_ids": claims}


def readiness(db, script_id, workspace_id):
    s = db.query(ScriptDocument).filter(ScriptDocument.id == script_id, ScriptDocument.workspace_id == workspace_id).first()
    if not s:
        return {"status": "NOT_FOUND"}
    approvals = db.query(ScriptApproval).filter(ScriptApproval.script_id == s.id).all()
    fcr = db.query(FactCheckRun).filter(FactCheckRun.script_id == s.id).all()
    return {"script_id": str(s.id), "status": s.status, "version": s.script_version,
            "approvals": len(approvals), "fact_check_runs": len(fcr)}
