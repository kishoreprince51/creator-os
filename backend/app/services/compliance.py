import hashlib
import json
from datetime import datetime
from pathlib import Path
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.models import (
    RightsHolder, LicenseRegistry, AssetRightsRecord, AssetPermissionGrant, ConsentRecord,
    PolicyRegistry, ComplianceRule, ComplianceAssessment, ComplianceFinding, DisclosureRecord,
    AssetLineage, ContentPassport, ProvenanceSignature, SimilarityAssessment, ComplianceOverride,
    LegalReviewCase, PolicyChangeHistory,
)
from app.models.base import new_uuid
from app.services.media_storage import storage_root


def ensure_seed(db: Session, workspace_id: str):
    # Licenses
    if not db.query(LicenseRegistry).first():
        licenses = [
            ("All Rights Reserved", "ARR", "all_rights_reserved", "UNKNOWN", "UNKNOWN", "UNKNOWN", "UNKNOWN"),
            ("CC0", "CC0-1.0", "creative_commons", "YES", "YES", "NO", "NO"),
            ("CC BY", "CC-BY-4.0", "creative_commons", "YES", "YES", "YES", "NO"),
            ("CC BY-NC", "CC-BY-NC-4.0", "creative_commons", "NO", "YES", "YES", "NO"),
            ("Public Domain", "PD", "public_domain", "YES", "YES", "NO", "NO"),
            ("Unknown", "UNKNOWN", "unknown", "UNKNOWN", "UNKNOWN", "UNKNOWN", "UNKNOWN"),
        ]
        for name, ident, cat, comm, mod, attr, sa in licenses:
            db.add(LicenseRegistry(id=new_uuid(), license_name=name, license_identifier=ident, license_category=cat,
                                    commercial_use=comm, modification_permission=mod, attribution_required=attr, share_alike=sa))
        db.commit()
    # Policy registry
    if not db.query(PolicyRegistry).first():
        p = PolicyRegistry(id=new_uuid(), policy_name="India IT Rules 2021 (as amended 10.02.2026)", policy_type="LEGAL",
                           jurisdiction="IN", source_url="https://www.meity.gov.in/static/uploads/2026/04/93820275c4f00a64fd82884731b6dec4.pdf",
                           version="2026-02-10", effective_from=datetime(2026,2,10), last_verified_at=datetime.utcnow(),
                           applicability="Configurable; applies according to service role. NEEDS_LEGAL_REVIEW for production.",
                           status="NEEDS_LEGAL_REVIEW")
        db.add(p)
        db.commit()
        # rules
        rules = [
            ("SGI_DEFINITION", "Classify synthetic media per notified definition", "MEDIUM", "true"),
            ("VOICE_CONSENT", "Voice/likeness consent required", "HIGH", "false"),
            ("COMMERCIAL_USE", "Commercial use permission required", "HIGH", "false"),
            ("ATTRIBUTION", "Attribution required where license requires", "MEDIUM", "true"),
            ("PROVENANCE_COMPLETE", "Provenance manifest complete", "MEDIUM", "true"),
        ]
        for code, desc, sev, over in rules:
            db.add(ComplianceRule(id=new_uuid(), policy_id=p.id, rule_code=code, rule_description=desc,
                                  trigger_conditions={}, severity=sev, required_action="Review", overridable=over, enabled="true"))
        db.commit()
    # Platform policies
    if not db.query(PolicyRegistry).filter(PolicyRegistry.policy_type == "PLATFORM").first():
        platforms = ["YouTube", "Instagram", "Facebook", "TikTok", "X"]
        for pl in platforms:
            db.add(PolicyRegistry(id=new_uuid(), policy_name=f"{pl} Disclosure Policy", policy_type="PLATFORM",
                                 jurisdiction="GLOBAL", source_url=None, version="unverified", last_verified_at=None,
                                 applicability=f"Platform-specific; verify current docs. Status NEEDS_REFRESH.",
                                 status="NEEDS_REFRESH"))
        db.commit()


def create_rights_holder(db, workspace_id, holder_type, holder_name, contact_reference=None, verification_status="UNVERIFIED"):
    rh = RightsHolder(id=new_uuid(), workspace_id=workspace_id, holder_type=holder_type, holder_name=holder_name,
                      contact_reference=contact_reference, verification_status=verification_status)
    db.add(rh); db.commit(); db.refresh(rh)
    return rh


def list_rights(db, workspace_id):
    items = db.query(AssetRightsRecord).filter(AssetRightsRecord.workspace_id == workspace_id).all()
    return [{"id": str(i.id), "asset_id": i.asset_id, "status": i.status, "commercial_permission": i.commercial_permission,
             "modification_permission": i.modification_permission, "distribution_permission": i.distribution_permission,
             "expiration_date": i.expiration_date.isoformat() if i.expiration_date else None} for i in items]


def create_rights(db, workspace_id, data):
    rr = AssetRightsRecord(id=new_uuid(), workspace_id=workspace_id, asset_id=data["asset_id"],
                           rights_holder_id=data.get("rights_holder_id"), license_id=data.get("license_id"),
                           source_url=data.get("source_url"), source_type=data.get("source_type"),
                           permission_scope=data.get("permission_scope"), commercial_permission=data.get("commercial_permission", "UNKNOWN"),
                           modification_permission=data.get("modification_permission", "UNKNOWN"),
                           distribution_permission=data.get("distribution_permission", "UNKNOWN"),
                           evidence_reference=data.get("evidence_reference"), status=data.get("status", "PENDING_REVIEW"))
    db.add(rr); db.commit(); db.refresh(rr)
    return {"id": str(rr.id)}


def get_rights(db, rid, workspace_id):
    rr = db.query(AssetRightsRecord).filter(AssetRightsRecord.id == rid, AssetRightsRecord.workspace_id == workspace_id).first()
    if not rr:
        return None
    return {"id": str(rr.id), "asset_id": rr.asset_id, "status": rr.status, "source_url": rr.source_url,
            "commercial_permission": rr.commercial_permission, "modification_permission": rr.modification_permission,
            "distribution_permission": rr.distribution_permission, "evidence_reference": rr.evidence_reference}


def patch_rights(db, rid, workspace_id, data):
    rr = db.query(AssetRightsRecord).filter(AssetRightsRecord.id == rid, AssetRightsRecord.workspace_id == workspace_id).first()
    if not rr:
        return False
    for k, v in data.items():
        if hasattr(rr, k):
            setattr(rr, k, v)
    db.commit()
    return True


def list_permissions(db, asset_id):
    items = db.query(AssetPermissionGrant).filter(AssetPermissionGrant.asset_id == asset_id).all()
    return [{"id": str(i.id), "operation": i.operation, "permitted": i.permitted, "scope": i.scope,
             "revoked_at": i.revoked_at.isoformat() if i.revoked_at else None} for i in items]


def create_permission(db, asset_id, data):
    pg = AssetPermissionGrant(id=new_uuid(), asset_id=asset_id, operation=data["operation"],
                             permitted=data["permitted"], scope=data.get("scope"),
                             granted_by=data.get("granted_by"), evidence_reference=data.get("evidence_reference"))
    db.add(pg); db.commit(); db.refresh(pg)
    return {"id": str(pg.id)}


def revoke_permission(db, pid):
    pg = db.query(AssetPermissionGrant).filter(AssetPermissionGrant.id == pid).first()
    if not pg:
        return False
    pg.revoked_at = datetime.utcnow()
    db.commit()
    return True


def list_consent(db, workspace_id):
    items = db.query(ConsentRecord).filter(ConsentRecord.workspace_id == workspace_id).all()
    return [{"id": str(i.id), "person_reference": i.person_reference, "consent_type": i.consent_type,
             "commercial_permission": i.commercial_permission, "distribution_permission": i.distribution_permission,
             "expires_at": i.expires_at.isoformat() if i.expires_at else None,
             "revoked_at": i.revoked_at.isoformat() if i.revoked_at else None,
             "verification_status": i.verification_status} for i in items]


def create_consent(db, workspace_id, data):
    cr = ConsentRecord(id=new_uuid(), workspace_id=workspace_id, person_reference=data["person_reference"],
                       consent_type=data["consent_type"], scope=data.get("scope"), permitted_use=data.get("permitted_use"),
                       commercial_permission=data.get("commercial_permission", "UNKNOWN"),
                       distribution_permission=data.get("distribution_permission", "UNKNOWN"),
                       consent_document_reference=data.get("consent_document_reference"),
                       granted_at=datetime.utcnow() if data.get("granted_at") is None else data.get("granted_at"),
                       expires_at=data.get("expires_at"), verification_status=data.get("verification_status", "UNVERIFIED"))
    db.add(cr); db.commit(); db.refresh(cr)
    return {"id": str(cr.id)}


def patch_consent(db, cid, workspace_id, data):
    cr = db.query(ConsentRecord).filter(ConsentRecord.id == cid, ConsentRecord.workspace_id == workspace_id).first()
    if not cr:
        return False
    for k, v in data.items():
        if hasattr(cr, k):
            setattr(cr, k, v)
    db.commit()
    return True


def revoke_consent(db, cid, workspace_id):
    cr = db.query(ConsentRecord).filter(ConsentRecord.id == cid, ConsentRecord.workspace_id == workspace_id).first()
    if not cr:
        return False
    cr.revoked_at = datetime.utcnow()
    db.commit()
    return True


def list_policies(db):
    items = db.query(PolicyRegistry).all()
    return [{"id": str(i.id), "policy_name": i.policy_name, "policy_type": i.policy_type, "jurisdiction": i.jurisdiction,
             "version": i.version, "status": i.status, "source_url": i.source_url,
             "last_verified_at": i.last_verified_at.isoformat() if i.last_verified_at else None} for i in items]


def create_policy(db, data):
    p = PolicyRegistry(id=new_uuid(), policy_name=data["policy_name"], policy_type=data["policy_type"],
                       jurisdiction=data["jurisdiction"], source_url=data.get("source_url"),
                       version=data.get("version"), applicability=data.get("applicability"),
                       status=data.get("status", "NEEDS_REVIEW"))
    db.add(p); db.commit(); db.refresh(p)
    return {"id": str(p.id)}


def patch_policy(db, pid, data):
    p = db.query(PolicyRegistry).filter(PolicyRegistry.id == pid).first()
    if not p:
        return False
    for k, v in data.items():
        if hasattr(p, k):
            setattr(p, k, v)
    db.commit()
    return True


def list_rules(db):
    items = db.query(ComplianceRule).all()
    return [{"id": str(i.id), "rule_code": i.rule_code, "severity": i.severity, "enabled": i.enabled,
             "overridable": i.overridable, "rule_description": i.rule_description} for i in items]


def create_assessment(db, workspace_id, data):
    a = ComplianceAssessment(id=new_uuid(), workspace_id=workspace_id, project_id=data.get("project_id"),
                            asset_id=data.get("asset_id"), destination_platform=data.get("destination_platform"),
                            jurisdiction=data.get("jurisdiction"), assessment_status="PENDING")
    db.add(a); db.commit(); db.refresh(a)
    return a


def run_policy_engine(db, assessment, rules_override=None):
    findings = []
    rules = db.query(ComplianceRule).filter(ComplianceRule.enabled == "true").all()
    # Simple configurable checks based on data attached later? We'll evaluate rights/consent
    # This function is generic; actual checks done in preflight.
    return findings


def create_finding(db, assessment_id, rule_code, severity, reason, evidence=None, recommended_action=None, overridable=True):
    f = ComplianceFinding(id=new_uuid(), assessment_id=assessment_id, rule_code=rule_code, severity=severity,
                          status="OPEN", reason=reason, evidence_references=evidence, recommended_action=recommended_action)
    db.add(f); db.commit(); db.refresh(f)
    return f


def list_reviews(db, workspace_id):
    # legal review cases
    items = db.query(LegalReviewCase).filter(LegalReviewCase.workspace_id == workspace_id).all()
    return [{"id": str(i.id), "case_type": i.case_type, "status": i.status, "description": i.description,
             "asset_id": i.asset_id, "project_id": i.project_id} for i in items]


def create_review(db, workspace_id, data):
    c = LegalReviewCase(id=new_uuid(), workspace_id=workspace_id, project_id=data.get("project_id"),
                        asset_id=data.get("asset_id"), case_type=data["case_type"],
                        description=data.get("description"), evidence=data.get("evidence"),
                        status=data.get("status", "OPEN"), assigned_reviewer=data.get("assigned_reviewer"))
    db.add(c); db.commit(); db.refresh(c)
    return {"id": str(c.id)}


def patch_review(db, rid, workspace_id, data):
    c = db.query(LegalReviewCase).filter(LegalReviewCase.id == rid, LegalReviewCase.workspace_id == workspace_id).first()
    if not c:
        return False
    for k, v in data.items():
        if hasattr(c, k):
            setattr(c, k, v)
    if data.get("status") == "RESOLVED":
        c.resolved_at = datetime.utcnow()
    db.commit()
    return True


def create_disclosure(db, workspace_id, data):
    dr = DisclosureRecord(id=new_uuid(), workspace_id=workspace_id, asset_id=data["asset_id"],
                          disclosure_type=data["disclosure_type"], platform=data.get("platform"),
                          classification=data["classification"], policy_reference=data.get("policy_reference"),
                          disclosure_text=data.get("disclosure_text"),
                          manual_action_required=data.get("manual_action_required", "false"),
                          confirmation_status=data.get("confirmation_status", "PENDING"))
    db.add(dr); db.commit(); db.refresh(dr)
    return {"id": str(dr.id)}


def list_disclosure(db, asset_id, workspace_id):
    items = db.query(DisclosureRecord).filter(DisclosureRecord.asset_id == asset_id, DisclosureRecord.workspace_id == workspace_id).all()
    return [{"id": str(i.id), "disclosure_type": i.disclosure_type, "platform": i.platform,
             "classification": i.classification, "confirmation_status": i.confirmation_status,
             "manual_action_required": i.manual_action_required} for i in items]


def assess_disclosure(data):
    # data: asset_type, ai_used, realistic_person, etc.
    ai_used = data.get("ai_used", False)
    realistic = data.get("realistic_person_or_event", False)
    routine = data.get("routine_editing", False)
    if routine and not ai_used:
        return "DISCLOSURE_NOT_INDICATED"
    if ai_used and realistic:
        return "DISCLOSURE_REQUIRED"
    if ai_used:
        return "PLATFORM_LABEL_REQUIRED"
    return "DISCLOSURE_NOT_INDICATED"


def create_lineage(db, parent, child, rel):
    al = AssetLineage(id=new_uuid(), parent_asset_id=parent, child_asset_id=child, relationship_type=rel)
    db.add(al); db.commit(); db.refresh(al)
    return {"id": str(al.id)}


def get_lineage(db, asset_id):
    # traverse children/parents
    parents = db.query(AssetLineage).filter(AssetLineage.child_asset_id == asset_id).all()
    children = db.query(AssetLineage).filter(AssetLineage.parent_asset_id == asset_id).all()
    return {
        "asset_id": asset_id,
        "parents": [{"parent": p.parent_asset_id, "rel": p.relationship_type} for p in parents],
        "children": [{"child": c.child_asset_id, "rel": c.relationship_type} for c in children],
    }


def generate_passport(db, workspace_id, data):
    asset_id = data["asset_id"]
    project_id = data.get("project_id")
    # build manifest from lineage/rights/disclosure
    manifest = {
        "asset_id": asset_id,
        "project_id": project_id,
        "generated_at": datetime.utcnow().isoformat(),
        "lineage": get_lineage(db, asset_id),
        "disclosure": [d for d in []],
    }
    # checksum of manifest
    checksum = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
    cp = ContentPassport(id=new_uuid(), workspace_id=workspace_id, asset_id=asset_id, project_id=project_id,
                         manifest=manifest, checksum=checksum, status="DRAFT")
    db.add(cp); db.commit(); db.refresh(cp)
    # signature placeholder (not a real signature)
    sig = ProvenanceSignature(id=new_uuid(), passport_id=cp.id, signing_key_reference="NOT_CONFIGURED",
                              signature_algorithm="sha256", signature_value=checksum,
                              verification_status="UNVERIFIED", signed_at=datetime.utcnow())
    db.add(sig); db.commit()
    return {"id": str(cp.id), "checksum": checksum}


def get_passport(db, pid, workspace_id):
    cp = db.query(ContentPassport).filter(ContentPassport.id == pid, ContentPassport.workspace_id == workspace_id).first()
    if not cp:
        return None
    sigs = db.query(ProvenanceSignature).filter(ProvenanceSignature.passport_id == cp.id).all()
    return {"id": str(cp.id), "asset_id": cp.asset_id, "project_id": cp.project_id, "status": cp.status,
            "checksum": cp.checksum, "manifest": cp.manifest,
            "signatures": [{"id": str(s.id), "verification_status": s.verification_status, "algorithm": s.signature_algorithm} for s in sigs]}


def verify_passport(db, pid, workspace_id):
    cp = db.query(ContentPassport).filter(ContentPassport.id == pid, ContentPassport.workspace_id == workspace_id).first()
    if not cp:
        return {"valid": False, "reason": "not found"}
    recomputed = hashlib.sha256(json.dumps(cp.manifest, sort_keys=True).encode()).hexdigest()
    return {"valid": recomputed == cp.checksum, "recomputed": recomputed, "stored": cp.checksum}


def create_similarity(db, workspace_id, data):
    sa = SimilarityAssessment(id=new_uuid(), workspace_id=workspace_id, source_asset_id=data["source_asset_id"],
                             compared_asset_id=data["compared_asset_id"], similarity_type=data["similarity_type"],
                             score=data.get("score"), model_or_algorithm=data.get("model_or_algorithm"),
                             evidence_reference=data.get("evidence_reference"),
                             assessment_status=data.get("assessment_status", "PENDING"))
    db.add(sa); db.commit(); db.refresh(sa)
    return {"id": str(sa.id)}


def list_similarity(db, workspace_id):
    items = db.query(SimilarityAssessment).filter(SimilarityAssessment.workspace_id == workspace_id).all()
    return [{"id": str(i.id), "source_asset_id": i.source_asset_id, "compared_asset_id": i.compared_asset_id,
             "similarity_type": i.similarity_type, "score": i.score, "assessment_status": i.assessment_status} for i in items]


def preflight(db, workspace_id, project_id, destination_platform, jurisdiction):
    ensure_seed(db, workspace_id)
    assessment = create_assessment(db, workspace_id, {"project_id": project_id, "destination_platform": destination_platform, "jurisdiction": jurisdiction})
    # gather rights for assets? We'll create a few findings based on available records
    # Check rights records in workspace
    rights = db.query(AssetRightsRecord).filter(AssetRightsRecord.workspace_id == workspace_id).all()
    # If any unknown/expired -> finding
    for r in rights:
        if r.status in ("UNKNOWN", "PENDING_REVIEW"):
            create_finding(db, assessment.id, "RIGHTS_UNKNOWN", "HIGH", f"Asset {r.asset_id} rights status {r.status}", recommended_action="Review rights", overridable=False)
        if r.expiration_date and r.expiration_date < datetime.utcnow():
            create_finding(db, assessment.id, "LICENSE_EXPIRED", "HIGH", f"Asset {r.asset_id} license expired", recommended_action="Renew or remove", overridable=False)
    # consent
    consents = db.query(ConsentRecord).filter(ConsentRecord.workspace_id == workspace_id).all()
    for c in consents:
        if c.revoked_at:
            create_finding(db, assessment.id, "CONSENT_REVOKED", "HIGH", f"Consent {c.id} revoked", recommended_action="Stop future use", overridable=False)
        if c.expires_at and c.expires_at < datetime.utcnow():
            create_finding(db, assessment.id, "CONSENT_EXPIRED", "MEDIUM", f"Consent {c.id} expired", recommended_action="Renew consent", overridable=True)
    # disclosure: if none -> finding
    discs = db.query(DisclosureRecord).filter(DisclosureRecord.workspace_id == workspace_id).all()
    if not discs:
        create_finding(db, assessment.id, "DISCLOSURE_MISSING", "MEDIUM", "No disclosure records", recommended_action="Assess disclosure", overridable=True)
    # provenance: check passports
    passports = db.query(ContentPassport).filter(ContentPassport.workspace_id == workspace_id).all()
    if not passports:
        create_finding(db, assessment.id, "PROVENANCE_MISSING", "LOW", "No content passports", recommended_action="Generate passport", overridable=True)
    # determine status
    findings = db.query(ComplianceFinding).filter(ComplianceFinding.assessment_id == assessment.id).all()
    has_hard = any(f.severity == "HIGH" and f.status == "OPEN" for f in findings)
    assessment.assessment_status = "BLOCKED" if has_hard else ("NEEDS_REVIEW" if findings else "PASS")
    db.commit()
    return assessment, findings


def readiness(db, workspace_id, project_id):
    assessments = db.query(ComplianceAssessment).filter(ComplianceAssessment.workspace_id == workspace_id, ComplianceAssessment.project_id == project_id).order_by(ComplianceAssessment.assessed_at.desc()).all()
    latest = assessments[0] if assessments else None
    findings = []
    if latest:
        findings = db.query(ComplianceFinding).filter(ComplianceFinding.assessment_id == latest.id).all()
    return {
        "project_id": project_id,
        "latest_assessment_id": str(latest.id) if latest else None,
        "status": latest.assessment_status if latest else "NOT_ASSESSED",
        "findings": [{"id": str(f.id), "rule_code": f.rule_code, "severity": f.severity, "status": f.status, "reason": f.reason} for f in findings],
    }
