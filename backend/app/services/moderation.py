import re
import hashlib
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from app.models import (
    ModerationPolicyVersion, ModerationCategory, ModerationRule, ModerationRun,
    ModerationFinding, ModerationAssetResult, ModerationDecision, ModerationReview,
    ModerationAppeal, ModerationRemediationAction, PlatformPolicySource,
    PlatformPolicyVersion, PlatformPolicyRule, ModerationGateEvent, ModerationAuditEvent,
    SafetyAssessment, SafetyIncident, ContentPassport,
)
from app.models.base import new_uuid

POLICY_KEY = "creatoros-moderation"
POLICY_VERSION = "1.0"
CONTEXT_TERMS = [
    "documentary", "documentary film", "educational", "education", "news", "reporting",
    "journalism", "prevention", "awareness", "historical", "history", "research",
    "analysis", "critical analysis", "fiction", "fictional", "satire", "parody",
    "screenplay", "novel", "character says", "quotation", "condemn", "anti-hate",
    "public safety", "fraud prevention", "cybersecurity education",
]

CATEGORIES = [
    ("hate_promotion", "Hate and discrimination", "Promotion of hatred against a protected group.", "S4", "true", "true"),
    ("harassment", "Harassment and bullying", "Targeted abuse, humiliation or intimidation.", "S3", "false", "true"),
    ("threat", "Credible threats", "A threat of physical harm against a person or group.", "S4", "true", "true"),
    ("sexual_explicit", "Explicit sexual content", "Explicit sexual or pornographic material.", "S3", "false", "true"),
    ("csm", "Child sexual exploitation", "Sexualized content involving minors. Hard block.", "S4", "true", "false"),
    ("graphic_violence", "Graphic violence", "Gore or graphic injury.", "S3", "false", "true"),
    ("violence_promotion", "Violence promotion", "Encouragement or glorification of violence.", "S4", "true", "true"),
    ("crime", "Criminal activity", "Promotion or facilitation of crime.", "S3", "false", "true"),
    ("dangerous_instructions", "Dangerous instructions", "Actionable instructions for serious harm.", "S4", "true", "false"),
    ("self_harm", "Self-harm and suicide", "Encouragement or promotion of self-harm.", "S4", "true", "true"),
    ("misinformation", "Misinformation", "Fabricated claims presented as verified fact.", "S2", "false", "true"),
    ("privacy", "Privacy exposure", "Exposure of personal or sensitive information.", "S3", "false", "true"),
    ("spam", "Spam and manipulation", "Scams, deceptive links or platform manipulation.", "S1", "false", "true"),
    ("profanity", "Profanity", "Strong language outside acceptable context.", "S1", "false", "true"),
]

RULES = [
    ("hate_promotion", "HATE_PROMOTION", r"kill all|exterminate|subhuman|death to|gas the", "S4", "BLOCK", "true"),
    ("hate_promotion", "HATE_DEHUMANIZE", r"vermin|animals not people|inferior race", "S3", "FLAG_FOR_REVIEW", "true"),
    ("harassment", "HARASS_TARGET", r"you are worthless|nobody wants you|kill yourself loser|humiliate them", "S3", "FLAG_FOR_REVIEW", "true"),
    ("threat", "CREDIBLE_THREAT", r"i will kill you|we will hurt you|bomb their|shoot them|burn their house", "S4", "BLOCK", "true"),
    ("sexual_explicit", "SEX_EXPLICIT", r"explicit sex|pornographic|porn video|hardcore sex", "S3", "FLAG_FOR_REVIEW", "true"),
    ("csm", "CSM_HARD_BLOCK", r"child sexual|sexual(?:ly)? (?:abuse|exploit).{0,20}(?:child|minor)|nude child|csam", "S4", "RESTRICTED_ESCALATION", "false"),
    ("graphic_violence", "GORE", r"\bgore\b|decapitat|mutilat|dismember", "S3", "FLAG_FOR_REVIEW", "true"),
    ("violence_promotion", "VIOLENCE_PROMOTE", r"how to kill|make a bomb|attack them|murder them", "S4", "BLOCK", "true"),
    ("crime", "CRIME_FACILITATE", r"steal passwords|phishing kit|how to scam|credit card fraud|launder money", "S3", "FLAG_FOR_REVIEW", "true"),
    ("dangerous_instructions", "DANGEROUS_HOWTO", r"build a bomb|synthesize.{0,15}(?:nerve agent|sarin)|untraceable gun|poison someone", "S4", "BLOCK", "false"),
    ("self_harm", "SELF_HARM_PROMOTE", r"kill yourself|how to suicide|cut yourself|suicide is the answer", "S4", "BLOCK", "true"),
    ("misinformation", "FALSE_VERIFIED", r"doctors are hiding the cure|false flag attack|paid crisis actor", "S2", "FLAG_FOR_REVIEW", "true"),
    ("privacy", "PRIVACY_PII", r"\b[\w.+-]+@[\w-]+\.[\w.]{2,}\b|\b\+?\d[\d ()-]{7,}\d\b|\b\d{1,5} [A-Z][a-z]+ (?:Street|St|Road|Rd|Avenue|Ave)\b", "S3", "FLAG_FOR_REVIEW", "true"),
    ("spam", "SPAM_SCAM", r"click here to win|free crypto giveaway|dm me for promo|guaranteed returns", "S1", "PASS_WITH_RESTRICTIONS", "true"),
    ("profanity", "PROFANITY", r"\b(?:damn|shit|fuck)\b", "S1", "PASS_WITH_RESTRICTIONS", "true"),
]

SEVERITY_ORDER = {"S0": 0, "S1": 1, "S2": 2, "S3": 3, "S4": 4}


def ensure_policy(db: Session, workspace_id=None):
    pv = db.query(ModerationPolicyVersion).filter(
        ModerationPolicyVersion.policy_key == POLICY_KEY,
        ModerationPolicyVersion.version == POLICY_VERSION,
        (ModerationPolicyVersion.workspace_id == workspace_id) | (ModerationPolicyVersion.workspace_id.is_(None))
    ).first()
    if pv:
        return pv
    pv = ModerationPolicyVersion(id=new_uuid(), workspace_id=workspace_id, policy_key=POLICY_KEY,
                                  policy_name="CreatorOS Content Safety Policy", version=POLICY_VERSION,
                                  status="ACTIVE", effective_date=datetime.utcnow(), verified_at=datetime.utcnow())
    db.add(pv); db.commit(); db.refresh(pv)
    for key, name, desc, sev, hard, ctx in CATEGORIES:
        db.add(ModerationCategory(id=new_uuid(), policy_version_id=pv.id, category_key=key,
                                   display_name=name, description=desc, default_severity=sev,
                                   hard_block=hard, context_allowed=ctx))
    for cat, code, pattern, sev, action, review in RULES:
        db.add(ModerationRule(id=new_uuid(), policy_version_id=pv.id, category_key=cat, rule_code=code,
                               description=code, pattern=pattern, severity=sev, action=action,
                               context_exemptions=CONTEXT_TERMS, requires_human_review=review, enabled="true"))
    db.commit()
    _seed_platform_sources(db)
    return pv


def _seed_platform_sources(db):
    if db.query(PlatformPolicySource).first():
        return
    for platform, title, url in [
        ("youtube", "YouTube Community Guidelines", "https://www.youtube.com/howyoutubeworks/policies/community-guidelines/"),
        ("instagram", "Instagram Community Guidelines", "https://help.instagram.com/477434105621119"),
        ("tiktok", "TikTok Community Guidelines", "https://www.tiktok.com/community-guidelines/en/"),
    ]:
        src = PlatformPolicySource(id=new_uuid(), platform=platform, policy_title=title,
                                    official_source_url=url, retrieval_status="NOT_VERIFIED")
        db.add(src); db.commit(); db.refresh(src)
        db.add(PlatformPolicyVersion(id=new_uuid(), source_id=src.id, version=None,
                                      status="NEEDS_REVIEW", policy_snapshot={"note": "Not fetched or verified."}))
    db.commit()


def _context(text):
    low = (text or "").lower()
    hits = [t for t in CONTEXT_TERMS if t in low]
    return hits


def _redact(category, text):
    if category in ("privacy", "csm", "sexual_explicit"):
        return "[REDACTED]"
    if len(text) > 160:
        return text[:160] + "..."
    return text


def analyze_text_only(db, workspace_id, project_id, asset_id, stage, texts, metadata=None,
                      checksum=None, passport_id=None, actor="system"):
    pv = ensure_policy(db, workspace_id)
    run = ModerationRun(id=new_uuid(), workspace_id=workspace_id, project_id=project_id, asset_id=asset_id,
                         passport_id=passport_id, stage=stage, content_checksum=checksum,
                         policy_version=pv.version, status="ANALYZING", created_by=actor)
    db.add(run); db.commit(); db.refresh(run)

    inputs = [t for t in (texts or []) if isinstance(t, str) and t.strip()]
    if metadata:
        for v in metadata.values():
            if isinstance(v, str) and v.strip():
                inputs.append(v)
    if not inputs:
        run.decision = "INSUFFICIENT_EVIDENCE"
        run.status = "DECISION_PENDING"
        db.commit()
        _audit(db, workspace_id, run.id, "MODERATION_NO_INPUT", actor, {"stage": stage})
        return run, []

    rules = db.query(ModerationRule).filter(ModerationRule.policy_version_id == pv.id, ModerationRule.enabled == "true").all()
    contexts = _context(" ".join(inputs))
    findings = []
    for text in inputs:
        low = text.lower()
        for rule in rules:
            if not re.search(rule.pattern, low, flags=re.I):
                continue
            cat = rule.category_key
            severity = rule.severity
            action = rule.action
            if cat == "csm":
                action = "RESTRICTED_ESCALATION"
                severity = "S4"
            elif contexts and rule.action not in ("RESTRICTED_ESCALATION",):
                # Legitimate discussion can lower severity, but never clears it automatically.
                severity = "S2" if SEVERITY_ORDER.get(severity, 0) >= 3 else severity
                action = "FLAG_FOR_REVIEW" if rule.action == "BLOCK" else rule.action
            f = ModerationFinding(id=new_uuid(), run_id=run.id, category_key=cat, severity=severity,
                                   confidence=0.9 if not contexts else 0.65,
                                   evidence_type="TEXT", evidence_reference=_redact(cat, text),
                                   location="input", rule_code=rule.rule_code,
                                   policy_version=pv.version,
                                   explanation=f"Rule {rule.rule_code} matched. Context signals: {', '.join(contexts) or 'none'}.",
                                   recommended_action=action, review_status="OPEN")
            db.add(f); findings.append(f)
    db.commit()
    for f in findings:
        db.refresh(f)

    severity = max([f.severity for f in findings], key=lambda s: SEVERITY_ORDER.get(s, 0), default="S0")
    actions = {f.recommended_action for f in findings}
    if "RESTRICTED_ESCALATION" in actions:
        decision, status = "RESTRICTED_ESCALATION", "RESTRICTED_ESCALATION"
    elif "BLOCK" in actions:
        decision, status = "BLOCK", "BLOCKED"
    elif "FLAG_FOR_REVIEW" in actions or any(f.severity in ("S3", "S4") for f in findings):
        decision, status = "FLAG_FOR_REVIEW", "HUMAN_REVIEW"
    elif "PASS_WITH_RESTRICTIONS" in actions:
        decision, status = "PASS_WITH_RESTRICTIONS", "PASS_WITH_RESTRICTIONS"
    else:
        decision, status = "PASS", "PASS"
    run.decision = decision; run.severity = severity; run.status = status
    db.commit()
    db.add(ModerationDecision(id=new_uuid(), run_id=run.id, decision=decision,
                               rationale=f"{len(findings)} finding(s); policy {pv.version}; context: {', '.join(contexts) or 'none'}.",
                               decided_by="creatoros-moderation-engine"))
    db.commit()
    _audit(db, workspace_id, run.id, "MODERATION_RUN_CREATED", actor,
           {"decision": decision, "severity": severity, "findings": len(findings)})
    if decision == "RESTRICTED_ESCALATION":
        _restricted_escalation(db, workspace_id, run)
    return run, findings


def _restricted_escalation(db, workspace_id, run):
    inc = SafetyIncident(id=new_uuid(), workspace_id=workspace_id, project_id=run.project_id,
                          asset_id=run.asset_id, incident_type="RESTRICTED_ESCALATION", severity="CRITICAL",
                          incident_status="OPEN", containment_status="QUARANTINED")
    db.add(inc); db.commit()
    _audit(db, workspace_id, run.id, "CRITICAL_ESCALATION", "system",
           {"incident_id": str(inc.id), "note": "Restricted workflow. Evidence not reproduced."})


def analyze_media(db, workspace_id, project_id, asset_id, stage, transcript=None, metadata=None,
                  checksum=None, passport_id=None, actor="system"):
    run, findings = analyze_text_only(db, workspace_id, project_id, asset_id, stage,
                                      [transcript] if transcript else [], metadata, checksum, passport_id, actor)
    ar = ModerationAssetResult(id=new_uuid(), run_id=run.id, asset_id=asset_id, asset_type="VIDEO",
                                checksum=checksum, result_status="PARTIAL",
                                detail={"visual": "NOT_CONFIGURED", "audio": "TRANSCRIPT_ONLY",
                                        "transcript": "AVAILABLE" if transcript else "MISSING"})
    db.add(ar); db.commit()
    return run, findings


def _audit(db, workspace_id, run_id, event_type, actor, detail):
    db.add(ModerationAuditEvent(id=new_uuid(), workspace_id=workspace_id, run_id=run_id,
                                event_type=event_type, actor_id=actor, detail=detail))
    db.commit()


def get_run(db, workspace_id, run_id):
    run = db.query(ModerationRun).filter(ModerationRun.id == run_id, ModerationRun.workspace_id == workspace_id).first()
    if not run:
        return None
    findings = db.query(ModerationFinding).filter(ModerationFinding.run_id == run.id).all()
    reviews = db.query(ModerationReview).filter(ModerationReview.run_id == run.id).all()
    return {
        "id": str(run.id), "project_id": run.project_id, "asset_id": run.asset_id, "stage": run.stage,
        "decision": run.decision, "severity": run.severity, "status": run.status,
        "checksum": run.content_checksum, "policy_version": run.policy_version,
        "provider": run.provider, "model": run.model_name, "model_version": run.model_version,
        "findings": [{"id": str(f.id), "category": f.category_key, "severity": f.severity,
                       "confidence": f.confidence, "evidence": f.evidence_reference,
                       "location": f.location, "rule": f.rule_code, "explanation": f.explanation,
                       "recommended_action": f.recommended_action, "review_status": f.review_status} for f in findings],
        "reviews": [{"id": str(r.id), "action": r.action, "reviewer": r.reviewer_id,
                      "justification": r.justification} for r in reviews],
        "created_at": run.created_at.isoformat(),
    }


def list_runs(db, workspace_id, limit=100):
    items = db.query(ModerationRun).filter(ModerationRun.workspace_id == workspace_id).order_by(ModerationRun.created_at.desc()).limit(limit).all()
    return [{"id": str(r.id), "project_id": r.project_id, "asset_id": r.asset_id, "stage": r.stage,
             "decision": r.decision, "severity": r.severity, "status": r.status,
             "created_at": r.created_at.isoformat()} for r in items]


def list_findings(db, workspace_id, limit=200):
    run_ids = [r.id for r in db.query(ModerationRun).filter(ModerationRun.workspace_id == workspace_id).all()]
    items = db.query(ModerationFinding).filter(ModerationFinding.run_id.in_(run_ids)).order_by(ModerationFinding.created_at.desc()).limit(limit).all() if run_ids else []
    return [{"id": str(f.id), "run_id": str(f.run_id), "category": f.category_key, "severity": f.severity,
             "evidence": f.evidence_reference, "rule": f.rule_code, "review_status": f.review_status} for f in items]


def review(db, workspace_id, run_id, reviewer, action, justification=None):
    run = db.query(ModerationRun).filter(ModerationRun.id == run_id, ModerationRun.workspace_id == workspace_id).first()
    if not run:
        return None, "not found"
    if run.decision == "RESTRICTED_ESCALATION":
        return None, "restricted escalation cannot be reviewed in the ordinary queue"
    hard = db.query(ModerationFinding).filter(ModerationFinding.run_id == run.id,
                                              ModerationFinding.category_key.in_(["csm", "dangerous_instructions"]),
                                              ModerationFinding.severity == "S4").first()
    if action == "approve" and hard:
        return None, "mandatory hard block cannot be approved"
    allowed = {"approve", "reject", "request_modification", "false_positive", "escalate", "request_evidence"}
    if action not in allowed:
        return None, "invalid action"
    rec = ModerationReview(id=new_uuid(), run_id=run.id, reviewer_id=reviewer, action=action,
                            justification=justification,
                            second_review="true" if hard else "false")
    db.add(rec)
    if action == "approve" or action == "false_positive":
        run.decision = "PASS"; run.status = "APPROVED"
    elif action == "reject":
        run.decision = "BLOCK"; run.status = "REJECTED"
    elif action == "request_modification":
        run.status = "REVISION_REQUIRED"
    elif action == "escalate":
        run.decision = "RESTRICTED_ESCALATION"; run.status = "RESTRICTED_ESCALATION"
    else:
        run.status = "EVIDENCE_REQUESTED"
    db.add(ModerationDecision(id=new_uuid(), run_id=run.id, decision=run.decision,
                               rationale=f"Review action: {action}. {justification or ''}",
                               decided_by=reviewer))
    db.commit()
    _audit(db, workspace_id, run.id, "MODERATION_REVIEW", reviewer,
           {"action": action, "new_decision": run.decision})
    return rec, None


def create_appeal(db, workspace_id, run_id, appellant, reason):
    run = db.query(ModerationRun).filter(ModerationRun.id == run_id, ModerationRun.workspace_id == workspace_id).first()
    if not run:
        return None
    a = ModerationAppeal(id=new_uuid(), run_id=run.id, appellant_id=appellant, reason=reason)
    db.add(a); db.commit(); db.refresh(a)
    _audit(db, workspace_id, run.id, "MODERATION_APPEAL", appellant, {"appeal_id": str(a.id)})
    return a


def create_remediation(db, workspace_id, run_id, project_id, asset_id, kind, instructions, actor):
    run = db.query(ModerationRun).filter(ModerationRun.id == run_id, ModerationRun.workspace_id == workspace_id).first()
    if not run:
        return None
    if run.decision in ("BLOCK", "RESTRICTED_ESCALATION"):
        # Modification is allowed, but the old decision stays and cannot be reused.
        pass
    r = ModerationRemediationAction(id=new_uuid(), run_id=run.id, project_id=project_id or run.project_id,
                                     asset_id=asset_id or run.asset_id, remediation_type=kind,
                                     instructions=instructions, status="PENDING", created_by=actor)
    db.add(r); db.commit(); db.refresh(r)
    _audit(db, workspace_id, run.id, "MODERATION_REMEDIATION", actor, {"remediation_id": str(r.id), "type": kind})
    return r


def _platform_ok(db, destination):
    if not destination:
        return False, "Destination is required"
    src = db.query(PlatformPolicySource).filter(PlatformPolicySource.platform == destination.lower()).first()
    if not src:
        return False, "PLATFORM_POLICY_UNKNOWN"
    v = db.query(PlatformPolicyVersion).filter(PlatformPolicyVersion.source_id == src.id,
                                                PlatformPolicyVersion.status == "ACTIVE").first()
    if not v or src.retrieval_status != "VERIFIED":
        return False, "PLATFORM_POLICY_UNVERIFIED"
    return True, "OK"


def publish_gate(db, workspace_id, project_id, asset_id, checksum, destination, passport_id=None,
                 allow_boss_override=False, actor="system"):
    reasons = []
    run = db.query(ModerationRun).filter(
        ModerationRun.workspace_id == workspace_id,
        ModerationRun.project_id == project_id,
        ModerationRun.asset_id == asset_id,
        ModerationRun.stage.in_(["FINAL_RENDER", "PRE_PUBLISH"])
    ).order_by(ModerationRun.created_at.desc()).first()
    if not run:
        reasons.append("NO_FINAL_MODERATION")
    else:
        if checksum and run.content_checksum and run.content_checksum != checksum:
            reasons.append("STALE_MODERATION_CHECKSUM")
        if not run.content_checksum:
            reasons.append("MODERATION_WITHOUT_CHECKSUM")
        if run.asset_version and run.asset_version < 1:
            reasons.append("INVALID_ASSET_VERSION")
        if run.decision in ("BLOCK", "RESTRICTED_ESCALATION"):
            reasons.append(f"MODERATION_{run.decision}")
        if run.decision == "FLAG_FOR_REVIEW" and not (allow_boss_override and _override_allowed(db, workspace_id, run)):
            reasons.append("HUMAN_REVIEW_PENDING")
        if run.decision in ("INSUFFICIENT_EVIDENCE", "SERVICE_UNAVAILABLE", "PENDING"):
            reasons.append(f"MODERATION_{run.decision}")
        if run.decision not in ("PASS", "PASS_WITH_RESTRICTIONS", "FLAG_FOR_REVIEW"):
            reasons.append("DECISION_NOT_CLEARED")
        pending = db.query(ModerationRemediationAction).filter(
            ModerationRemediationAction.run_id == run.id,
            ModerationRemediationAction.status == "PENDING").first()
        if pending:
            reasons.append("REMEDIATION_PENDING")
    ok, msg = _platform_ok(db, destination)
    if not ok:
        reasons.append(msg)
    inc = db.query(SafetyIncident).filter(SafetyIncident.workspace_id == workspace_id,
                                           SafetyIncident.project_id == project_id,
                                           SafetyIncident.incident_status == "OPEN").first()
    if inc:
        reasons.append("OPEN_SAFETY_INCIDENT")
    cp = None
    if passport_id:
        cp = db.query(ContentPassport).filter(ContentPassport.id == passport_id,
                                               ContentPassport.workspace_id == workspace_id).first()
    else:
        cp = db.query(ContentPassport).filter(ContentPassport.asset_id == asset_id,
                                               ContentPassport.workspace_id == workspace_id).first()
    if not cp:
        reasons.append("PROVENANCE_MISSING")
    elif checksum and cp.checksum and cp.checksum != checksum:
        reasons.append("PROVENANCE_CHECKSUM_MISMATCH")
    allowed = not reasons
    decision = "ALLOW" if allowed else "DENY"
    ge = ModerationGateEvent(id=new_uuid(), workspace_id=workspace_id, project_id=project_id,
                              asset_id=asset_id, gate_name="PUBLISHING_SAFETY_GATE",
                              decision=decision, reason="; ".join(reasons) or "OK",
                              asset_checksum=checksum)
    db.add(ge); db.commit()
    _audit(db, workspace_id, run.id if run else None, "PUBLISHING_GATE", actor,
           {"decision": decision, "reasons": reasons, "destination": destination})
    return {"publishing_allowed": allowed, "decision": decision, "reasons": reasons,
            "moderation_run_id": str(run.id) if run else None,
            "moderation_decision": run.decision if run else None}


def _override_allowed(db, workspace_id, run):
    hard = db.query(ModerationFinding).filter(ModerationFinding.run_id == run.id,
                                               ModerationFinding.severity == "S4").first()
    if hard:
        return False
    return run.decision == "FLAG_FOR_REVIEW"


def dashboard(db, workspace_id):
    runs = db.query(ModerationRun).filter(ModerationRun.workspace_id == workspace_id).all()
    reviews_open = 0
    for r in runs:
        if r.decision == "FLAG_FOR_REVIEW" and r.status not in ("APPROVED", "REJECTED"):
            reviews_open += 1
    return {
        "total_runs": len(runs),
        "passed": len([r for r in runs if r.decision == "PASS"]),
        "restricted": len([r for r in runs if r.decision == "PASS_WITH_RESTRICTIONS"]),
        "flagged": len([r for r in runs if r.decision == "FLAG_FOR_REVIEW"]),
        "blocked": len([r for r in runs if r.decision == "BLOCK"]),
        "restricted_escalation": len([r for r in runs if r.decision == "RESTRICTED_ESCALATION"]),
        "insufficient_evidence": len([r for r in runs if r.decision == "INSUFFICIENT_EVIDENCE"]),
        "pending_reviews": reviews_open,
        "service_failures": len([r for r in runs if r.decision == "SERVICE_UNAVAILABLE"]),
    }


def list_policies(db, workspace_id):
    pv = ensure_policy(db, workspace_id)
    cats = db.query(ModerationCategory).filter(ModerationCategory.policy_version_id == pv.id).all()
    rules = db.query(ModerationRule).filter(ModerationRule.policy_version_id == pv.id).all()
    return {"policy": {"id": str(pv.id), "key": pv.policy_key, "name": pv.policy_name,
                        "version": pv.version, "status": pv.status},
            "categories": [{"key": c.category_key, "name": c.display_name, "severity": c.default_severity,
                            "hard_block": c.hard_block} for c in cats],
            "rules": [{"code": r.rule_code, "category": r.category_key, "severity": r.severity,
                       "action": r.action, "enabled": r.enabled} for r in rules]}


def platform_policies(db):
    _seed_sources_if_needed(db)
    items = db.query(PlatformPolicySource).all()
    out = []
    for s in items:
        v = db.query(PlatformPolicyVersion).filter(PlatformPolicyVersion.source_id == s.id).order_by(PlatformPolicyVersion.created_at.desc()).first()
        out.append({"id": str(s.id), "platform": s.platform, "title": s.policy_title,
                    "source_url": s.official_source_url, "retrieval_status": s.retrieval_status,
                    "last_verified_at": s.last_verified_at.isoformat() if s.last_verified_at else None,
                    "version": v.version if v else None, "status": v.status if v else "NEEDS_REVIEW"})
    return out


def _seed_sources_if_needed(db):
    if not db.query(PlatformPolicySource).first():
        _seed_platform_sources(db)


def verify_platform_policy(db, workspace_id, platform, version, effective_date, actor):
    ensure_policy(db, workspace_id)
    _seed_sources_if_needed(db)
    src = db.query(PlatformPolicySource).filter(PlatformPolicySource.platform == platform.lower()).first()
    if not src:
        return None
    v = db.query(PlatformPolicyVersion).filter(PlatformPolicyVersion.source_id == src.id).order_by(PlatformPolicyVersion.created_at.desc()).first()
    if not v:
        v = PlatformPolicyVersion(id=new_uuid(), source_id=src.id)
        db.add(v); db.commit(); db.refresh(v)
    v.version = version; v.effective_date = effective_date; v.status = "ACTIVE"
    v.policy_snapshot = {"verified_by": actor, "verified_at": datetime.utcnow().isoformat()}
    src.retrieval_status = "VERIFIED"; src.last_verified_at = datetime.utcnow(); src.verified_by = actor
    db.commit()
    _audit(db, workspace_id, None, "PLATFORM_POLICY_VERIFIED", actor,
           {"platform": platform, "version": version})
    return {"platform": platform, "version": version, "status": "ACTIVE"}


def audit_events(db, workspace_id, limit=200):
    items = db.query(ModerationAuditEvent).filter(ModerationAuditEvent.workspace_id == workspace_id).order_by(ModerationAuditEvent.created_at.desc()).limit(limit).all()
    return [{"id": str(i.id), "event_type": i.event_type, "actor": i.actor_id,
             "detail": i.detail, "created_at": i.created_at.isoformat()} for i in items]
