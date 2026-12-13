import os
import pytest

os.environ.setdefault("DATABASE_URL", "sqlite:///./test_creatoros.db")
os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")

from fastapi.testclient import TestClient

from app.main import app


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
        yield c


@pytest.fixture
def boss_client(client):
    r = client.post("/api/v1/auth/login", json={"email": "boss@creatoros.local", "password": "ChangeMe123!"})
    assert r.status_code == 200, r.text
    return client
