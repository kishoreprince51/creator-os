"""Strategy helpers: topic selection, calendar and repetition avoidance."""
from __future__ import annotations

from collections import Counter
from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.models.automation import AutomationCycle, AutomationPolicy, ContentCalendarEntry
from app.models.base import new_uuid


def choose_topic(db: Session, workspace_id: str, policy: AutomationPolicy,
                 requested_topic: Optional[str] = None) -> Dict[str, Any]:
    allowed = [t for t in (policy.allowed_topics or []) if isinstance(t, str) and t.strip()]
    prohibited = [p.lower() for p in (policy.prohibited_topics or []) if isinstance(p, str)]
    if requested_topic:
        if any(p and p in requested_topic.lower() for p in prohibited):
            return {"ok": False, "reason": "Requested topic is prohibited by policy"}
        if allowed and requested_topic not in allowed:
            if not any(requested_topic.lower() == a.lower() for a in allowed):
                return {"ok": False, "reason": "Requested topic is not in the allowed topics list"}
        candidates = [requested_topic]
    else:
        candidates = [t for t in allowed if not any(p and p in t.lower() for p in prohibited)]
        if not candidates:
            return {"ok": False, "reason": "No allowed topics are configured"}

    recent_rows = db.query(AutomationCycle).filter(
        AutomationCycle.workspace_id == workspace_id,
        AutomationCycle.topic.is_not(None),
    ).order_by(AutomationCycle.started_at.desc()).limit(20).all()
    recent = [r.topic for r in recent_rows if r.topic]
    cooldown = int(policy.repeat_cooldown_cycles or 0)
    recent_window = recent[:cooldown] if cooldown > 0 else []
    counts = Counter(recent)
    # Prefer topics not used in the cooldown window, then least used overall.
    candidates.sort(key=lambda t: (1 if t in recent_window else 0, counts.get(t, 0)))
    topic = candidates[0]
    formats = policy.content_formats or []
    return {
        "ok": True,
        "topic": topic,
        "avoided_recent": [t for t in recent_window if t != topic],
        "usage_counts": {t: counts.get(t, 0) for t in (policy.allowed_topics or [])},
        "recommended_format": formats[0] if formats else "short_vertical",
        "platforms": policy.platforms or ["youtube"],
        "note": "Topic ordering avoids recent repeats; not a prediction of performance.",
    }


def schedule_calendar_entry(db: Session, workspace_id: str, topic: str,
                            platform: Optional[str], fmt: Optional[str],
                            cycle_id: Optional[str] = None, priority: int = 5) -> ContentCalendarEntry:
    entry = ContentCalendarEntry(
        id=new_uuid(), workspace_id=workspace_id, cycle_id=cycle_id, topic=topic,
        platform=platform, format=fmt, priority=priority, status="PLANNED",
        scheduled_for=datetime.utcnow(), created_at=datetime.utcnow(),
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry
