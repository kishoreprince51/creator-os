"""Automated QA and compliance gate with a persistent decision record.

PASS -> eligible for automatic publishing.
FAIL -> quarantine.
UNCERTAIN -> quarantine and report for manual review.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.services import moderation
from app.services.render_verification_service import render_verification_service


def evaluate(db: Session, workspace_id: str, cycle_id: str, output_path: str,
             checksum: str, title: str, script: str,
             rights: Optional[Dict[str, Any]] = None,
             actor: str = "autonomous-qa") -> Dict[str, Any]:
    reasons = []
    # 1. Technical QA on the real file
    try:
        technical = render_verification_service.verify(output_path)
    except Exception as exc:
        technical = {"status": "FAILED", "error": str(exc)[:300], "checks": {}}
    tech_status = technical.get("status")
    tech_ok = tech_status in ("PASS", "PASS_WITH_WARNINGS")
    if not tech_ok:
        reasons.append(f"technical_qa={tech_status}")

    # 2. Content compliance on title and narration
    moderation_run_id = None
    moderation_decision = "NOT_RUN"
    findings = 0
    try:
        run, found = moderation.analyze_text_only(
            db, workspace_id, None, str(cycle_id), "FINAL_RENDER",
            [t for t in [title, script] if t], checksum=checksum, actor=actor,
        )
        moderation_run_id = str(run.id)
        moderation_decision = run.decision
        findings = len(found or [])
    except Exception as exc:
        reasons.append(f"moderation_error={str(exc)[:120]}")
        moderation_decision = "ERROR"

    blocked = moderation_decision in ("BLOCK", "RESTRICTED_ESCALATION")
    passed_mod = moderation_decision in ("PASS", "PASS_WITH_RESTRICTIONS")
    uncertain_mod = moderation_decision in ("FLAG_FOR_REVIEW", "INSUFFICIENT_EVIDENCE",
                                            "SERVICE_UNAVAILABLE", "PENDING", "ERROR")

    # 3. Rights documentation
    rights = rights or {}
    rights_documented = bool(rights.get("documented"))
    if not rights_documented:
        reasons.append("rights_not_documented")

    if (not tech_ok) or blocked:
        decision = "FAIL"
    elif tech_ok and passed_mod and rights_documented:
        decision = "PASS"
    elif uncertain_mod or not rights_documented:
        decision = "UNCERTAIN"
    else:
        decision = "UNCERTAIN"

    if decision == "PASS":
        reasons.append("all_checks_passed")
    record = {
        "decision": decision,
        "technical": technical,
        "moderation": {"run_id": moderation_run_id, "decision": moderation_decision,
                       "findings": findings},
        "rights": rights,
        "reasons": reasons,
        "checksum": checksum,
        "evaluated_at": datetime.utcnow().isoformat(),
        "policy": "PASS->auto-publish; FAIL->quarantine; UNCERTAIN->manual review",
    }
    return record
