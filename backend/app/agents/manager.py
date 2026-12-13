from sqlalchemy.orm import Session
from typing import List, Dict, Any
from app.models import Agent, Task, Project, Workspace
from app.models.base import new_uuid
from app.services.task_state import transition
from app.services.notifications import create_notification
from app.services.audit import record_audit

AGENT_KEY_MAP = {
    "research": "researcher",
    "media": "media_ingestion",
    "video_analysis": "video_analysis",
    "video_creation": "video_creator",
    "rights": "rights",
    "qa": "qa",
    "publishing": "publishing",
    "analytics": "analytics",
}

IMPLEMENTED_AGENTS = {"manager", "researcher", "media_ingestion", "video_analysis", "creator"}


def get_agent_by_key(db: Session, workspace_id: str, key: str):
    return db.query(Agent).filter(Agent.workspace_id == workspace_id, Agent.agent_key == key).first()


def plan_instruction(db: Session, workspace_id: str, instruction: str, project_id: str | None = None, actor_id: str | None = None):
    # Create parent task
    parent = Task(
        id=new_uuid(),
        workspace_id=workspace_id,
        project_id=project_id,
        agent_id=None,
        task_type="MANAGER_INSTRUCTION",
        title=f"Manager instruction: {instruction[:80]}",
        description=instruction,
        input_payload={"instruction": instruction},
        status="CREATED",
        priority=5,
    )
    db.add(parent)
    db.commit()
    db.refresh(parent)

    # transition to planning (use RUNNING as executing planning)
    transition(parent, "QUEUED")
    parent.started_at = None
    db.commit()
    transition(parent, "RUNNING")
    db.commit()

    # simple keyword-based decomposition
    lowered = instruction.lower()
    subtasks_specs: List[Dict[str, Any]] = []

    if any(k in lowered for k in ["research", "discover", "find", "trend"]):
        subtasks_specs.append({"type": "RESEARCH", "agent_key": "researcher", "title": "Research and discovery"})
    if any(k in lowered for k in ["media", "ingest", "upload", "asset"]):
        subtasks_specs.append({"type": "MEDIA_INGESTION", "agent_key": "media_ingestion", "title": "Media ingestion"})
    if any(k in lowered for k in ["analyze", "transcript", "understand video"]):
        subtasks_specs.append({"type": "VIDEO_ANALYSIS", "agent_key": "video_analysis", "title": "Video analysis"})
    if any(k in lowered for k in ["script", "create video", "generate video", "video"]):
        subtasks_specs.append({"type": "VIDEO_CREATION", "agent_key": "video_creator", "title": "Video creation"})
    if any(k in lowered for k in ["rights", "compliance", "license"]):
        subtasks_specs.append({"type": "RIGHTS_CHECK", "agent_key": "rights", "title": "Rights and compliance"})
    if any(k in lowered for k in ["moderate", "safety", "policy", "publish", "upload youtube"]):
        subtasks_specs.append({"type": "MODERATION_CHECK", "agent_key": None, "title": "Content safety moderation gate"})
    if any(k in lowered for k in ["qa", "quality", "render check"]):
        subtasks_specs.append({"type": "QA_CHECK", "agent_key": "qa", "title": "Quality assurance"})
    if any(k in lowered for k in ["publish", "upload youtube", "instagram"]):
        subtasks_specs.append({"type": "PUBLISH", "agent_key": "publishing", "title": "Publishing"})
    if any(k in lowered for k in ["analytics", "performance", "metrics"]):
        subtasks_specs.append({"type": "ANALYTICS", "agent_key": "analytics", "title": "Analytics"})

    if not subtasks_specs:
        subtasks_specs.append({"type": "GENERIC_TASK", "agent_key": None, "title": "Execute instruction"})

    created_tasks = []
    for spec in subtasks_specs:
        agent = None
        agent_id = None
        if spec["agent_key"]:
            agent = get_agent_by_key(db, workspace_id, spec["agent_key"])
            if agent:
                agent_id = agent.id

        implemented = spec["agent_key"] is None or spec["agent_key"] in (a.agent_key for a in [])  # placeholder
        # determine if agent implemented
        is_implemented = (spec["agent_key"] is None) or (spec["agent_key"] == "manager")
        # Actually only manager implemented; others not
        is_implemented = spec["agent_key"] is None

        task = Task(
            id=new_uuid(),
            workspace_id=workspace_id,
            project_id=project_id,
            parent_task_id=parent.id,
            agent_id=agent_id,
            task_type=spec["type"],
            title=spec["title"],
            description=f"Subtask for: {instruction}",
            input_payload={"instruction": instruction, "agent_key": spec["agent_key"]},
            status="CREATED",
            priority=5,
        )
        db.add(task)
        db.commit()
        db.refresh(task)

        # If assigned agent not implemented or inactive, mark BLOCKED
        if spec["agent_key"] is not None:
            agent_obj = get_agent_by_key(db, workspace_id, spec["agent_key"])
            if agent_obj is None or agent_obj.status != "ACTIVE" or spec["agent_key"] not in IMPLEMENTED_AGENTS:
                transition(task, "BLOCKED")
                task.error_code = "NOT_IMPLEMENTED"
                task.error_message = f"Agent '{spec['agent_key']}' is not implemented or inactive in Phase 1."
                db.commit()
                create_notification(db, workspace_id, "Task blocked", task.error_message, level="warning",
                                   category="task", reference_type="task", reference_id=task.id)
            else:
                transition(task, "QUEUED")
                db.commit()
        else:
            # generic: manager can mark succeeded? Keep queued for execution by worker; but no worker. Mark succeeded as planned? 
            # We'll mark QUEUED; execution engine not implemented -> leave queued. Actually to reflect planning done, mark SUCCEEDED? 
            # Better: mark BLOCKED? No. Keep QUEUED.
            transition(task, "QUEUED")
            db.commit()

        created_tasks.append(task)

    # parent completes planning
    parent.output_payload = {"plan": [t.task_type for t in created_tasks], "subtask_ids": [str(t.id) for t in created_tasks]}
    transition(parent, "SUCCEEDED")
    parent.completed_at = None
    from datetime import datetime, timezone
    parent.completed_at = datetime.now(timezone.utc)
    db.commit()

    record_audit(db, workspace_id, "manager", "MANAGER_INSTRUCTION_PLANNED",
                 actor_id=actor_id, resource_type="task", resource_id=parent.id,
                 details={"subtasks": [str(t.id) for t in created_tasks]})

    create_notification(db, workspace_id, "Manager plan created",
                        f"Created {len(created_tasks)} subtask(s).", level="info", category="task",
                        reference_type="task", reference_id=parent.id)

    return parent, created_tasks
