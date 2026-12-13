import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path
from sqlalchemy.orm import Session

from app.models import (
    ReleaseClearanceRun, ReleaseClearanceItem, ReleaseClearanceDecision,
    ReleaseClearanceDependency, ReleaseClearanceInvalidation, DestinationClearanceResult,
    DestinationAccountEligibility, ReleaseApproval, ReleaseException,
    ReleaseEvidencePackage, ReleaseEvidenceItem, ReleaseAuthorization, ReleaseAuditEvent,
    ComplianceAssessment, ComplianceFinding, ModerationRun, ModerationFinding,
    ContentPassport, AssetHashRecord, C2PAVerificationRun, ProductionRenderQAReport,
    PlatformPolicySource, PlatformPolicyVersion,
)
from app.models.base import new_uuid
from app.services.media_storage import storage_root

BLOCKING = {"BLOCKED", "FAIL", "FAILED", "INVALID", "MISMATCH", "RESTRICTED_ESCALATION", "REJECTED"}
REVIEW = {"NEEDS_REVIEW", "FLAG_FOR_REVIEW", "HUMAN_REVIEW", "UNVERIFIED", "EXPIRED", "INVALIDATED"}
UNKNOWN = {"UNKNOWN", "NOT_CHECKED", "NOT_PRESENT", "NOT_CONFIGURED", "INSUFFICIENT_EVIDENCE"}
CLEAR = {"CLEAR", "PASS", "PASS_WITH_RESTRICTIONS", "CLEAR_WITH_OBLIGATIONS", "VALID", "VALID_BUT_UNTRUSTED", "VERIFIED"}


def _audit(db, workspace_id, run_id, event_type, actor, detail):
    db.add(ReleaseAuditEvent(id=new_uuid(), workspace_id=workspace_id, run_id=run_id,
                              event_type=event_type, actor_id=actor, detail=detail))
    db.commit()


def _item(db, run, key, status, decision, evidence=None, source=None, detail=None):
    db.add(ReleaseClearanceItem(id=new_uuid(), run_id=run.id, check_key=key, status=status,
                                 decision=decision, evidence_reference=evidence, source_id=source,
                                 detail=detail or {}))
    db.commit()


def rights_check(db, run, rights_id=None):
    q = db.query(ComplianceAssessment).filter(ComplianceAssessment.workspace_id == run.workspace_id,
                                               ComplianceAssessment.asset_id == run.asset_id)
    a = db.query(ComplianceAssessment).filter(ComplianceAssessment.id == rights_id).first() if rights_id else q.order_by(ComplianceAssessment.assessed_at.desc()).first()
    if not a:
        return "UNKNOWN", "Rights assessment not found", None, {}
    findings = db.query(ComplianceFinding).filter(ComplianceFinding.assessment_id == a.id).all()
    open_hard = [f for f in findings if f.status == "OPEN" and f.severity in ("HIGH", "CRITICAL")]
    if a.assessment_status == "BLOCKED" or open_hard:
        return "BLOCKED", "Rights assessment blocked or has open high findings", str(a.id), {"findings": len(findings)}
    if a.assessment_status == "NEEDS_REVIEW" or any(f.status == "OPEN" for f in findings):
        return "NEEDS_REVIEW", "Rights review is incomplete", str(a.id), {"findings": len(findings)}
    if a.assessment_status == "PASS":
        obligations = ["Attribution and license obligations apply."] if any(f.status != "RESOLVED" for f in findings) else []
        return "CLEAR_WITH_OBLIGATIONS" if obligations else "CLEAR", "Rights assessment passed", str(a.id), {"obligations": obligations}
    return "UNKNOWN", f"Rights status {a.assessment_status}", str(a.id), {}


def safety_check(db, run, moderation_id=None):
    q = db.query(ModerationRun).filter(ModerationRun.workspace_id == run.workspace_id,
                                        ModerationRun.asset_id == run.asset_id,
                                        ModerationRun.stage.in_(["FINAL_RENDER", "PRE_PUBLISH"]))
    m = db.query(ModerationRun).filter(ModerationRun.id == moderation_id).first() if moderation_id else q.order_by(ModerationRun.created_at.desc()).first()
    if not m:
        return "UNKNOWN", "No final-render moderation run", None, {}
    if m.content_checksum and m.content_checksum != run.checksum:
        return "BLOCKED", "Moderation checksum differs from the release checksum", str(m.id), {}
    if m.decision in ("BLOCK", "RESTRICTED_ESCALATION"):
        return "BLOCKED", f"Moderation decision {m.decision}", str(m.id), {}
    if m.decision in ("FLAG_FOR_REVIEW", "INSUFFICIENT_EVIDENCE", "SERVICE_UNAVAILABLE", "PENDING"):
        return "NEEDS_REVIEW", f"Moderation decision {m.decision}", str(m.id), {}
    ob = ["Restrictions apply to this release."] if m.decision == "PASS_WITH_RESTRICTIONS" else []
    return ("CLEAR_WITH_OBLIGATIONS" if ob else "CLEAR"), f"Moderation decision {m.decision}", str(m.id), {"obligations": ob}


def provenance_check(db, run):
    cp = db.query(ContentPassport).filter(ContentPassport.id == run.passport_id).first() if run.passport_id else \
        db.query(ContentPassport).filter(ContentPassport.asset_id == run.asset_id,
                                          ContentPassport.workspace_id == run.workspace_id).order_by(ContentPassport.created_at.desc()).first()
    if not cp:
        return "UNKNOWN", "Content Passport not found", None, {}
    h = db.query(AssetHashRecord).filter(AssetHashRecord.asset_id == run.asset_id,
                                          AssetHashRecord.digest == run.checksum).order_by(AssetHashRecord.calculated_at.desc()).first()
    if not h:
        return "BLOCKED", "Asset hash does not match any recorded integrity value", None, {}
    if h.calculation_status == "HASH_MISMATCH":
        return "BLOCKED", "Asset hash mismatch recorded", str(h.id), {}
    ver = db.query(C2PAVerificationRun).filter(C2PAVerificationRun.asset_id == run.asset_id).order_by(C2PAVerificationRun.created_at.desc()).first()
    if not ver:
        return "CLEAR_WITH_OBLIGATIONS", "Passport and file hash present; no C2PA verification", str(cp.id), {"c2pa": "NOT_CHECKED"}
    detail = {"c2pa": ver.overall_status, "signature": ver.signature_status, "binding": ver.binding_status,
              "trust": ver.trust_status, "revocation": ver.revocation_status}
    if ver.binding_status == "MISMATCH" or ver.signature_status == "INVALID":
        return "BLOCKED", "C2PA verification failed", str(ver.id), detail
    if ver.trust_status != "TRUSTED":
        return "CLEAR_WITH_OBLIGATIONS", "Provenance valid; signer is not trusted", str(ver.id), detail
    return "CLEAR", "Provenance and C2PA verified", str(ver.id), detail


def qa_check(db, run, qa_id=None):
    if qa_id:
        q = db.query(ProductionRenderQAReport).filter(ProductionRenderQAReport.id == qa_id).first()
    else:
        q = db.query(ProductionRenderQAReport).filter(ProductionRenderQAReport.output_checksum == run.checksum).order_by(ProductionRenderQAReport.created_at.desc()).first()
    if not q:
        return "UNKNOWN", "No technical QA report for this checksum", None, {}
    if q.final_status in ("FAIL", "FAILED", "BLOCKED"):
        return "BLOCKED", f"Technical QA status {q.final_status}", str(q.id), {}
    if q.final_status in ("PASS", "PASS_WITH_WARNINGS"):
        ob = ["Technical warnings remain."] if q.final_status == "PASS_WITH_WARNINGS" else []
        return ("CLEAR_WITH_OBLIGATIONS" if ob else "CLEAR"), f"Technical QA {q.final_status}", str(q.id), {"obligations": ob}
    return "NEEDS_REVIEW", f"Technical QA status {q.final_status}", str(q.id), {}


def disclosure_check(db, run, disclosure=None):
    disclosure = disclosure or {}
    required = disclosure.get("required") or []
    provided = disclosure.get("provided") or []
    if disclosure.get("ai_generated") is None:
        return "UNKNOWN", "AI generation status was not supplied", None, {}
    if not disclosure.get("ai_generated"):
        return "CLEAR", "No AI-generated depiction reported", None, {}
    missing = [r for r in required if r not in provided]
    if missing:
        return "NEEDS_REVIEW", f"Missing required disclosure fields: {', '.join(missing)}", None, {"missing": missing}
    return "CLEAR_WITH_OBLIGATIONS", "AI disclosure present", None, {"provided": provided}


def platform_check(db, run):
    src = db.query(PlatformPolicySource).filter(PlatformPolicySource.platform == run.destination.lower()).first()
    if not src or src.retrieval_status != "VERIFIED":
        return "UNKNOWN", "Platform policy source is not verified", str(src.id) if src else None, {}
    v = db.query(PlatformPolicyVersion).filter(PlatformPolicyVersion.source_id == src.id,
                                                PlatformPolicyVersion.status == "ACTIVE").order_by(PlatformPolicyVersion.created_at.desc()).first()
    if not v:
        return "UNKNOWN", "No active platform policy version", str(src.id), {}
    return "CLEAR", f"Platform policy {v.version} verified", str(v.id), {"policy_version": v.version}


def account_check(db, run):
    a = db.query(DestinationAccountEligibility).filter(
        DestinationAccountEligibility.workspace_id == run.workspace_id,
        DestinationAccountEligibility.platform == run.destination.lower(),
        DestinationAccountEligibility.account_id == run.destination_account_id).first()
    if not a:
        return "UNKNOWN", "Destination account is not registered", None, {"account_authorized": "UNKNOWN"}
    if a.authorization_status != "AUTHORIZED":
        return "UNKNOWN", f"Account authorization is {a.authorization_status}", str(a.id), {"account_authorized": a.authorization_status}
    if a.api_access_status != "AVAILABLE":
        return "UNKNOWN", f"API access is {a.api_access_status}", str(a.id), {"api_capability": a.api_access_status}
    return "CLEAR", "Account and API access verified", str(a.id), {"account_authorized": "AUTHORIZED", "api_capability": "AVAILABLE"}


def _fingerprint(run, checks):
    body = {
        "asset_id": run.asset_id, "asset_version": run.asset_version, "checksum": run.checksum,
        "destination": run.destination, "account": run.destination_account_id,
        "passport": run.passport_id, "rights": run.rights_assessment_id,
        "moderation": run.moderation_run_id, "qa": run.qa_report_id,
        "checks": {k: v[0] for k, v in checks.items()},
    }
    return hashlib.sha256(json.dumps(body, sort_keys=True, default=str).encode()).hexdigest()


def evaluate(db, workspace_id, project_id, asset_id, asset_version, checksum, destination,
             destination_account_id, passport_id=None, rights_assessment_id=None,
             moderation_run_id=None, qa_report_id=None, disclosure=None, actor="system"):
    if not checksum or len(checksum) < 32:
        return None, "A valid final file checksum is required"
    if not destination or not destination_account_id:
        return None, "Destination and destination account are required"
    run = ReleaseClearanceRun(id=new_uuid(), workspace_id=workspace_id, project_id=project_id,
                               asset_id=asset_id, asset_version=asset_version, checksum=checksum,
                               passport_id=passport_id, rights_assessment_id=rights_assessment_id,
                               moderation_run_id=moderation_run_id, qa_report_id=qa_report_id,
                               destination=destination.lower(), destination_account_id=destination_account_id,
                               status="RUNNING", created_by=actor,
                               expires_at=datetime.utcnow() + timedelta(days=7))
    db.add(run); db.commit(); db.refresh(run)

    checks = {
        "rights": rights_check(db, run, rights_assessment_id),
        "safety": safety_check(db, run, moderation_run_id),
        "provenance": provenance_check(db, run),
        "technical_qa": qa_check(db, run, qa_report_id),
        "ai_disclosure": disclosure_check(db, run, disclosure),
        "platform_policy": platform_check(db, run),
        "account": account_check(db, run),
    }
    for key, (status, reason, evidence, detail) in checks.items():
        _item(db, run, key, status, status, evidence, None, {"reason": reason, **(detail or {})})
        db.add(ReleaseClearanceDependency(id=new_uuid(), run_id=run.id, dependency_key=key,
                                           dependency_value=f"{status}:{evidence or ''}"))
    db.commit()

    statuses = [v[0] for v in checks.values()]
    if any(s in BLOCKING for s in statuses):
        decision = "BLOCKED"
    elif any(s in UNKNOWN for s in statuses):
        decision = "UNKNOWN"
    elif any(s in REVIEW for s in statuses):
        decision = "NEEDS_REVIEW"
    else:
        decision = "AWAITING_BOSS_APPROVAL"
    obligations = []
    for v in checks.values():
        obligations.extend((v[3] or {}).get("obligations", []))
    run.status = decision
    run.decision = decision
    run.fingerprint = _fingerprint(run, checks)
    run.summary = "; ".join(f"{k}={v[0]}" for k, v in checks.items())
    db.commit()
    db.add(ReleaseClearanceDecision(id=new_uuid(), run_id=run.id, decision=decision,
                                     rationale=run.summary, actor_id="release-orchestrator"))
    dr = DestinationClearanceResult(id=new_uuid(), run_id=run.id, destination=run.destination,
                                     status=decision,
                                     content_eligible=checks["platform_policy"][0],
                                     account_authorized=(checks["account"][3] or {}).get("account_authorized", "UNKNOWN"),
                                     api_capability=(checks["account"][3] or {}).get("api_capability", "UNKNOWN"),
                                     upload_ready="UNKNOWN" if decision != "CLEARED" else "READY",
                                     blockers=[k for k, v in checks.items() if v[0] in BLOCKING or v[0] in UNKNOWN or v[0] in REVIEW],
                                     obligations=obligations)
    db.add(dr); db.commit()
    _audit(db, workspace_id, run.id, "CLEARANCE_EVALUATED", actor,
           {"decision": decision, "destination": run.destination})
    return run, None


def get_run(db, workspace_id, run_id):
    r = db.query(ReleaseClearanceRun).filter(ReleaseClearanceRun.id == run_id,
                                              ReleaseClearanceRun.workspace_id == workspace_id).first()
    if not r:
        return None
    items = db.query(ReleaseClearanceItem).filter(ReleaseClearanceItem.run_id == r.id).all()
    dest = db.query(DestinationClearanceResult).filter(DestinationClearanceResult.run_id == r.id).all()
    approvals = db.query(ReleaseApproval).filter(ReleaseApproval.run_id == r.id).all()
    return {
        "id": str(r.id), "project_id": r.project_id, "asset_id": r.asset_id, "asset_version": r.asset_version,
        "checksum": r.checksum, "passport_id": r.passport_id, "destination": r.destination,
        "account": r.destination_account_id, "decision": r.decision, "status": r.status,
        "summary": r.summary, "expires_at": r.expires_at.isoformat() if r.expires_at else None,
        "items": [{"check": i.check_key, "status": i.status, "evidence": i.evidence_reference,
                    "detail": i.detail} for i in items],
        "destinations": [{"destination": d.destination, "status": d.status,
                           "content_eligible": d.content_eligible, "account_authorized": d.account_authorized,
                           "api_capability": d.api_capability, "upload_ready": d.upload_ready,
                           "blockers": d.blockers, "obligations": d.obligations} for d in dest],
        "approvals": [{"id": str(a.id), "decision": a.decision, "by": a.approved_by,
                        "checksum": a.checksum, "revoked_at": a.revoked_at.isoformat() if a.revoked_at else None} for a in approvals],
        "created_at": r.created_at.isoformat(),
    }


def list_runs(db, workspace_id, limit=100):
    items = db.query(ReleaseClearanceRun).filter(ReleaseClearanceRun.workspace_id == workspace_id).order_by(ReleaseClearanceRun.created_at.desc()).limit(limit).all()
    return [{"id": str(r.id), "asset_id": r.asset_id, "destination": r.destination,
             "decision": r.decision, "status": r.status, "created_at": r.created_at.isoformat()} for r in items]


def approve(db, workspace_id, run_id, actor, explanation, obligations=None, expires_days=7):
    r = db.query(ReleaseClearanceRun).filter(ReleaseClearanceRun.id == run_id,
                                              ReleaseClearanceRun.workspace_id == workspace_id).first()
    if not r:
        return None, "clearance not found"
    if r.decision == "BLOCKED":
        return None, "blocked clearance cannot be approved"
    if r.decision == "UNKNOWN":
        return None, "clearance with unknown checks cannot be approved"
    if r.decision == "NEEDS_REVIEW":
        return None, "clearance needs review before approval"
    if r.decision not in ("AWAITING_BOSS_APPROVAL", "CLEARED_WITH_OBLIGATIONS"):
        return None, f"clearance is {r.decision}"
    a = ReleaseApproval(id=new_uuid(), run_id=r.id, destination=r.destination, asset_id=r.asset_id,
                         asset_version=r.asset_version, checksum=r.checksum, decision="CLEARED",
                         approved_by=actor, explanation=explanation,
                         expires_at=datetime.utcnow() + timedelta(days=max(1, expires_days)))
    db.add(a)
    r.decision = "CLEARED_WITH_OBLIGATIONS" if obligations else "CLEARED"
    r.status = r.decision
    r.updated_at = datetime.utcnow()
    db.commit(); db.refresh(a)
    _audit(db, workspace_id, r.id, "CLEARANCE_APPROVED", actor,
           {"approval_id": str(a.id), "obligations": obligations or []})
    return a, None


def reject(db, workspace_id, run_id, actor, explanation):
    r = db.query(ReleaseClearanceRun).filter(ReleaseClearanceRun.id == run_id,
                                              ReleaseClearanceRun.workspace_id == workspace_id).first()
    if not r:
        return None
    r.decision = "BLOCKED"; r.status = "BLOCKED"
    db.add(ReleaseClearanceDecision(id=new_uuid(), run_id=r.id, decision="BLOCKED",
                                     rationale=explanation, actor_id=actor))
    db.commit()
    _audit(db, workspace_id, r.id, "CLEARANCE_REJECTED", actor, {"reason": explanation})
    return r


def revoke(db, workspace_id, run_id, actor, reason):
    r = db.query(ReleaseClearanceRun).filter(ReleaseClearanceRun.id == run_id,
                                              ReleaseClearanceRun.workspace_id == workspace_id).first()
    if not r:
        return None
    approvals = db.query(ReleaseApproval).filter(ReleaseApproval.run_id == r.id, ReleaseApproval.revoked_at.is_(None)).all()
    for a in approvals:
        a.revoked_at = datetime.utcnow()
    r.decision = "INVALIDATED"; r.status = "INVALIDATED"
    db.commit()
    _audit(db, workspace_id, r.id, "CLEARANCE_REVOKED", actor, {"reason": reason})
    return r


def revalidate(db, workspace_id, run_id, actor="system"):
    r = db.query(ReleaseClearanceRun).filter(ReleaseClearanceRun.id == run_id,
                                              ReleaseClearanceRun.workspace_id == workspace_id).first()
    if not r:
        return None, "clearance not found"
    items = db.query(ReleaseClearanceItem).filter(ReleaseClearanceItem.run_id == r.id).all()
    checks = {i.check_key: (i.status, "", i.evidence_reference, i.detail or {}) for i in items}
    # Refresh the mandatory inputs that can change without a new clearance request.
    checks["rights"] = rights_check(db, r, r.rights_assessment_id)
    checks["safety"] = safety_check(db, r, r.moderation_run_id)
    checks["provenance"] = provenance_check(db, r)
    checks["technical_qa"] = qa_check(db, r, r.qa_report_id)
    checks["platform_policy"] = platform_check(db, r)
    checks["account"] = account_check(db, r)
    new_fp = _fingerprint(r, checks)
    if new_fp != r.fingerprint:
        db.add(ReleaseClearanceInvalidation(id=new_uuid(), run_id=r.id,
                                             reason="Dependency values changed.", previous_fingerprint=r.fingerprint,
                                             new_fingerprint=new_fp))
        r.decision = "INVALIDATED"; r.status = "INVALIDATED"; r.fingerprint = new_fp
        db.commit()
        _audit(db, workspace_id, r.id, "CLEARANCE_INVALIDATED", actor, {"reason": "dependency_changed"})
        return r, "invalidated"
    return r, "unchanged"


def evidence_package(db, workspace_id, run_id):
    r = db.query(ReleaseClearanceRun).filter(ReleaseClearanceRun.id == run_id,
                                              ReleaseClearanceRun.workspace_id == workspace_id).first()
    if not r:
        return None
    data = get_run(db, workspace_id, run_id)
    pkg = ReleaseEvidencePackage(id=new_uuid(), run_id=r.id, destination=r.destination)
    payload = {"package_version": "1", "clearance": data,
               "limitations": "This package is evidence, not legal certification."}
    root = storage_root() / "release_packages"
    root.mkdir(parents=True, exist_ok=True)
    path = root / f"{r.id}.json"
    path.write_text(json.dumps(payload, indent=2, sort_keys=True))
    rel = str(path.relative_to(storage_root())).replace("\\", "/")
    chk = hashlib.sha256(path.read_bytes()).hexdigest()
    pkg.storage_reference = rel; pkg.checksum = chk
    db.add(pkg); db.commit(); db.refresh(pkg)
    for item in data["items"]:
        db.add(ReleaseEvidenceItem(id=new_uuid(), package_id=pkg.id, item_key=item["check"],
                                    reference=item["evidence"], checksum=None))
    db.commit()
    _audit(db, workspace_id, r.id, "EVIDENCE_PACKAGE_CREATED", "system", {"package_id": str(pkg.id)})
    return {"id": str(pkg.id), "storage_reference": rel, "checksum": chk}


def authorization_check(db, workspace_id, asset_id, asset_version, checksum, destination, account_id):
    r = db.query(ReleaseClearanceRun).filter(
        ReleaseClearanceRun.workspace_id == workspace_id,
        ReleaseClearanceRun.asset_id == asset_id,
        ReleaseClearanceRun.asset_version == asset_version,
        ReleaseClearanceRun.checksum == checksum,
        ReleaseClearanceRun.destination == destination.lower(),
        ReleaseClearanceRun.destination_account_id == account_id,
    ).order_by(ReleaseClearanceRun.created_at.desc()).first()
    blockers = []
    if not r:
        blockers.append("NO_MATCHING_CLEARANCE")
    else:
        if r.decision not in ("CLEARED", "CLEARED_WITH_OBLIGATIONS"):
            blockers.append(f"CLEARANCE_{r.decision}")
        if r.expires_at and r.expires_at < datetime.utcnow():
            blockers.append("CLEARANCE_EXPIRED")
        a = db.query(ReleaseApproval).filter(ReleaseApproval.run_id == r.id,
                                              ReleaseApproval.revoked_at.is_(None)).order_by(ReleaseApproval.approved_at.desc()).first()
        if not a:
            blockers.append("APPROVAL_MISSING")
        else:
            if a.checksum != checksum or a.asset_version != asset_version:
                blockers.append("APPROVAL_BINDING_MISMATCH")
            if a.expires_at and a.expires_at < datetime.utcnow():
                blockers.append("APPROVAL_EXPIRED")
    allowed = not blockers
    pkg = db.query(ReleaseEvidencePackage).filter(ReleaseEvidencePackage.run_id == r.id).order_by(ReleaseEvidencePackage.created_at.desc()).first() if r else None
    auth = ReleaseAuthorization(id=new_uuid(), run_id=r.id if r else None, clearance_id=str(r.id) if r else None,
                                 asset_id=asset_id, asset_version=asset_version, checksum=checksum,
                                 destination=destination.lower(), destination_account_id=account_id,
                                 authorized="true" if allowed else "false",
                                 decision="AUTHORIZED" if allowed else "DENIED",
                                 blockers=blockers, evidence_package_id=str(pkg.id) if pkg else None,
                                 expires_at=datetime.utcnow() + timedelta(minutes=15) if allowed else None)
    db.add(auth); db.commit(); db.refresh(auth)
    _audit(db, workspace_id, r.id if r else None, "AUTHORIZATION_CHECK", "publishing-gate",
           {"authorized": allowed, "blockers": blockers})
    return {"authorized": allowed, "authorization_id": str(auth.id),
            "clearance_id": str(r.id) if r else None, "asset_id": asset_id,
            "asset_version": asset_version, "expected_sha256": checksum,
            "destination": destination, "destination_account_id": account_id,
            "decision": auth.decision, "blockers": blockers,
            "evidence_package_id": str(pkg.id) if pkg else None,
            "expires_at": auth.expires_at.isoformat() if auth.expires_at else None}


def dashboard(db, workspace_id):
    runs = db.query(ReleaseClearanceRun).filter(ReleaseClearanceRun.workspace_id == workspace_id).all()
    return {
        "total": len(runs),
        "running": len([r for r in runs if r.status == "RUNNING"]),
        "ready_for_approval": len([r for r in runs if r.status == "AWAITING_BOSS_APPROVAL"]),
        "cleared": len([r for r in runs if r.decision in ("CLEARED", "CLEARED_WITH_OBLIGATIONS")]),
        "needs_review": len([r for r in runs if r.decision in ("NEEDS_REVIEW", "UNKNOWN")]),
        "blocked": len([r for r in runs if r.decision == "BLOCKED"]),
        "invalidated": len([r for r in runs if r.decision == "INVALIDATED"]),
        "expired": len([r for r in runs if r.expires_at and r.expires_at < datetime.utcnow()]),
    }


def audit_events(db, workspace_id, limit=200):
    items = db.query(ReleaseAuditEvent).filter(ReleaseAuditEvent.workspace_id == workspace_id).order_by(ReleaseAuditEvent.created_at.desc()).limit(limit).all()
    return [{"id": str(i.id), "event": i.event_type, "actor": i.actor_id,
             "detail": i.detail, "created_at": i.created_at.isoformat()} for i in items]
