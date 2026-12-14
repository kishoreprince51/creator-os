import os
import pytest

os.environ.setdefault("DATABASE_URL", "sqlite:///./test_creatoros.db")
os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")

from fastapi.testclient import TestClient

from app.main import app
from app.database import SessionLocal
from app.models import User, Workspace
from app.models.base import new_uuid
from app.utils.security import hash_password


def _ensure_boss():
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == "boss@creatoros.local").first()
        if not user:
            user = User(
                id=new_uuid(),
                email="boss@creatoros.local",
                password_hash=hash_password("ChangeMe123!"),
                full_name="Boss",
                role="boss",
                is_active=True,
                is_superuser=True,
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            ws = Workspace(id=new_uuid(), name="Default Workspace", slug="default", owner_id=user.id)
            db.add(ws)
            db.commit()
            from app.models.user import workspace_members
            db.execute(workspace_members.insert().values(user_id=user.id, workspace_id=ws.id))
            db.commit()
            from app.services.agent_registry import seed_agents
            from app.services.creator import seed_creator_models
            try:
                seed_agents(db, str(ws.id))
            except Exception:
                pass
            try:
                seed_creator_models(db, str(ws.id))
            except Exception:
                pass
    finally:
        db.close()


@pytest.fixture(scope="session", autouse=True)
def _clean_db():
    db_path = "test_creatoros.db"
    if os.path.exists(db_path):
        os.remove(db_path)
    yield
    if os.path.exists(db_path):
        try:
            os.remove(db_path)
        except OSError:
            pass



@pytest.fixture
def client():
    with TestClient(app) as c:
        _ensure_boss()
        yield c


@pytest.fixture
def boss_client(client):
    _ensure_boss()
    r = client.post("/api/v1/auth/login", json={"email": "boss@creatoros.local", "password": "ChangeMe123!"})
    assert r.status_code == 200, r.text
    return client
