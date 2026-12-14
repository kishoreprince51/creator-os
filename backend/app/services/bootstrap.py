from sqlalchemy.orm import Session
from app.models import User, Workspace
from app.models.base import new_uuid
from app.config import settings
from app.services.agent_registry import seed_agents
from app.services.creator import seed_creator_models


def bootstrap(db: Session):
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
