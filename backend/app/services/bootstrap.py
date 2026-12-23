from sqlalchemy.orm import Session
from app.models import User, Workspace
from app.models.base import new_uuid
from app.config import settings
from app.services.agent_registry import seed_agents
from app.services.creator import seed_creator_models


def remove_retired_platforms(db: Session):
    """Remove seed rows for retired platforms. TikTok is not supported."""
    from app.models import (
        PlatformPolicySource, PlatformPolicyVersion, PlatformPolicyRule,
        PlatformExportProfile, PolicyRegistry, ComplianceRule, RenderPlan,
    )
    for src in db.query(PlatformPolicySource).filter(PlatformPolicySource.platform.ilike("tiktok")).all():
        for v in db.query(PlatformPolicyVersion).filter(PlatformPolicyVersion.source_id == src.id).all():
            db.query(PlatformPolicyRule).filter(PlatformPolicyRule.policy_version_id == v.id).delete(synchronize_session=False)
            db.delete(v)
        db.delete(src)
    for p in db.query(PlatformExportProfile).filter(PlatformExportProfile.destination_platform.ilike("tiktok")).all():
        if not db.query(RenderPlan).filter(RenderPlan.export_profile_id == p.id).first():
            db.delete(p)
    for p in db.query(PolicyRegistry).filter(PolicyRegistry.policy_name == "TikTok Disclosure Policy").all():
        if not db.query(ComplianceRule).filter(ComplianceRule.policy_id == p.id).first():
            db.delete(p)
    db.commit()


def bootstrap(db: Session):
    remove_retired_platforms(db)
    user = db.query(User).filter(User.email == "boss@creatoros.local").first()
    # Preserve existing Boss account; do not create or reset default credentials.
    if user is None:
        # First-run: no administrator exists yet. Setup wizard will create one.
        return None, None
    # create default workspace if none for user
    ws = db.query(Workspace).filter(Workspace.owner_id == user.id).first()
    if not ws:
        ws = Workspace(
            id=new_uuid(),
            name=settings.WORKSPACE_DEFAULT_NAME,
            slug="default",
            owner_id=user.id,
        )
        db.add(ws)
        db.commit()
        db.refresh(ws)
        from app.models.user import workspace_members
        exists = db.execute(workspace_members.select().where(
            (workspace_members.c.user_id == user.id) & (workspace_members.c.workspace_id == ws.id)
        )).first()
        if not exists:
            db.execute(workspace_members.insert().values(user_id=user.id, workspace_id=ws.id))
            db.commit()
    try:
        seed_agents(db, str(ws.id))
    except Exception:
        pass
    try:
        seed_creator_models(db, str(ws.id))
    except Exception:
        pass
    return user, ws
