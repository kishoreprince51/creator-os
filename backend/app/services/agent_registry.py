from sqlalchemy.orm import Session
from app.models import Agent, AgentCapability, AgentPermission
from app.models.base import new_uuid

AGENT_DEFINITIONS = [
    ("manager", "Manager Agent", "Central coordinator and delegation", "1.0.0", ["plan", "delegate", "track", "retry", "escalate", "approve_request"], ["manage_tasks", "manage_agents"], "ACTIVE"),
    ("researcher", "Researcher Agent", "Research and discovery", "1.0.0", ["research", "discover", "github_search", "model_discovery", "paper_search"], ["research"], "ACTIVE"),
    ("creator", "Creator Agent", "AI video creation", "1.0.0", ["brief", "script", "storyboard", "generate"], ["creator"], "ACTIVE"),
    ("media_ingestion", "Media Ingestion Agent", "Upload and asset ingestion", "1.0.0", ["ingest", "upload", "metadata", "transcribe", "frames", "scenes"], ["media"], "ACTIVE"),
    ("video_analysis", "Video Analysis Agent", "Transcription and video understanding", "1.0.0", ["transcribe", "analyze", "audio_analysis"], ["video_analysis"], "ACTIVE"),
    ("video_creator", "Video Creator Agent", "Scripts and video generation", "1.0.0", ["script", "generate"], ["video_creation"], "INACTIVE"),
    ("rights", "Rights & Compliance Agent", "Rights and compliance", "1.0.0", ["rights_check", "license_check", "consent_check", "policy_check"], ["rights"], "ACTIVE"),
    ("disclosure", "Disclosure Assessment Agent", "AI disclosure classification", "1.0.0", ["disclosure_assess", "platform_disclosure"], ["disclosure"], "ACTIVE"),
    ("provenance", "Provenance Agent", "Content passport and provenance", "1.0.0", ["passport_generate", "lineage"], ["provenance"], "ACTIVE"),
    ("originality", "Originality Assessment Agent", "Similarity analysis", "1.0.0", ["similarity_assess"], ["originality"], "ACTIVE"),
    ("compliance_review", "Compliance Review Agent", "Compliance review queue", "1.0.0", ["review", "preflight"], ["compliance_review"], "ACTIVE"),
    ("qa", "QA Agent", "Rendering and quality verification", "1.0.0", ["qa", "verify"], ["qa"], "INACTIVE"),
    ("publishing", "Publishing Agent", "Platform publishing", "1.0.0", ["publish"], ["publish"], "INACTIVE"),
    ("analytics", "Analytics Agent", "Performance analysis", "1.0.0", ["analytics"], ["analytics"], "INACTIVE"),
]


def seed_agents(db: Session, workspace_id: str):
    existing = {a.agent_key for a in db.query(Agent).filter(Agent.workspace_id == workspace_id).all()}
    for key, name, desc, version, caps, perms, status in AGENT_DEFINITIONS:
        if key in existing:
            continue
        agent = Agent(
            id=new_uuid(),
            workspace_id=workspace_id,
            agent_key=key,
            name=name,
            description=desc,
            version=version,
            status=status,
            health_status="HEALTHY" if status == "ACTIVE" else "UNKNOWN",
            config={},
        )
        db.add(agent)
        db.commit()
        db.refresh(agent)
        for c in caps:
            db.add(AgentCapability(id=new_uuid(), agent_id=agent.id, capability=c))
        for p in perms:
            db.add(AgentPermission(id=new_uuid(), agent_id=agent.id, permission=p, granted=True))
        db.commit()
    return True
