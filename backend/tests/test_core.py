from app.services.task_state import can_transition, transition, InvalidTransition
from app.services.retry_policy import is_retryable, backoff_seconds


def test_task_state_valid_transitions():
    assert can_transition("CREATED", "QUEUED")
    assert can_transition("FAILED", "QUEUED")
    assert not can_transition("SUCCEEDED", "QUEUED")
    assert not can_transition("CANCELLED", "RUNNING")


def test_transition_raises_invalid():
    class T:
        status = "SUCCEEDED"
    try:
        transition(T(), "QUEUED")
        assert False, "expected raise"
    except InvalidTransition:
        pass


def test_retry_policy():
    assert is_retryable("NETWORK_ERROR") is True
    assert is_retryable("NOT_IMPLEMENTED") is False
    assert backoff_seconds(0) == 1
    assert backoff_seconds(10) == 60


def test_auth_and_me(boss_client):
    r = boss_client.get("/api/v1/auth/me")
    assert r.status_code == 200
    data = r.json()
    assert data["email"] == "boss@creatoros.local"
    assert data["role"] == "boss"


def test_unauthenticated_returns_401(client):
    r = client.get("/api/v1/auth/me")
    assert r.status_code == 401


def test_dashboard_overview(boss_client):
    r = boss_client.get("/api/v1/dashboard/overview")
    assert r.status_code == 200
    data = r.json()
    assert data["registered_agents"] == 23
    assert data["active_agents"] == 19


def test_agent_registry(boss_client):
    r = boss_client.get("/api/v1/agents")
    assert r.status_code == 200
    agents = r.json()
    assert len(agents) == 23
    keys = {a["agent_key"]: a["status"] for a in agents}
    assert keys["manager"] == "ACTIVE"
    assert keys["researcher"] == "ACTIVE"


def test_manager_planning_blocked(boss_client):
    r = boss_client.post("/api/v1/manager/instructions", json={"instruction": "research trends and create video then publish"})
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "SUCCEEDED"
    # Phase 12 added a content-safety moderation gate subtask (MODERATION_CHECK),
    # so a research+video+publish instruction now yields 4 subtasks.
    assert len(data["subtasks"]) == 4
    research_st = [s for s in data["subtasks"] if s["task_type"] == "RESEARCH"][0]
    assert research_st["status"] == "QUEUED"
    moderation_st = [s for s in data["subtasks"] if s["task_type"] == "MODERATION_CHECK"][0]
    assert moderation_st["status"] == "QUEUED"
    for s in data["subtasks"]:
        if s["task_type"] in ("VIDEO_CREATION", "PUBLISH"):
            assert s["status"] == "BLOCKED"
            assert s["error_code"] == "NOT_IMPLEMENTED"


def test_task_create_idempotency(boss_client):
    payload = {"title": "t1", "task_type": "GENERIC_TASK", "idempotency_key": "key-1"}
    r1 = boss_client.post("/api/v1/tasks", json=payload)
    assert r1.status_code == 200
    r2 = boss_client.post("/api/v1/tasks", json=payload)
    assert r2.status_code == 200
    assert r1.json()["id"] == r2.json()["id"]


def test_task_cancel_and_retry_rules(boss_client):
    r = boss_client.post("/api/v1/tasks", json={"title": "cancellable", "task_type": "GENERIC_TASK"})
    tid = r.json()["id"]
    # cancel
    rc = boss_client.post(f"/api/v1/tasks/{tid}/cancel")
    assert rc.status_code == 200
    assert rc.json()["status"] == "CANCELLED"
    # retry should fail (cancelled not retryable state? status cancelled not in FAILED/BLOCKED)
    rr = boss_client.post(f"/api/v1/tasks/{tid}/retry")
    assert rr.status_code == 400


def test_approval_flow(boss_client):
    # create a task first
    tr = boss_client.post("/api/v1/tasks", json={"title": "approval task", "task_type": "GENERIC_TASK"})
    tid = tr.json()["id"]
    # request approval
    ar = boss_client.post("/api/v1/approvals", json={"task_id": tid, "approval_type": "publish"})
    assert ar.status_code == 200
    aid = ar.json()["id"]
    # approve
    ap = boss_client.post(f"/api/v1/approvals/{aid}/approve")
    assert ap.status_code == 200
    assert ap.json()["status"] == "APPROVED"


def test_health_endpoint(boss_client):
    r = boss_client.get("/api/v1/dashboard/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] in ("healthy", "degraded")


def test_projects_crud(boss_client):
    r = boss_client.post("/api/v1/projects", json={"name": "P1"})
    assert r.status_code == 200
    pid = r.json()["id"]
    g = boss_client.get(f"/api/v1/projects/{pid}")
    assert g.status_code == 200
    assert g.json()["name"] == "P1"
    u = boss_client.patch(f"/api/v1/projects/{pid}", json={"name": "P2"})
    assert u.json()["name"] == "P2"
    d = boss_client.delete(f"/api/v1/projects/{pid}")
    assert d.status_code == 200
