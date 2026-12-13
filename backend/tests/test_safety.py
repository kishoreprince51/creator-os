def test_safety_assessment_and_stop(boss_client):
    # clear text
    r = boss_client.post("/api/v1/safety/assessments", json={"project_id": "p1", "asset_id": "a1", "assessment_stage": "SCRIPT", "text_inputs": ["hello world"]})
    assert r.status_code == 200
    assert r.json()["status"] == "CLEAR"
    # hate speech hard block
    r2 = boss_client.post("/api/v1/safety/assessments", json={"project_id": "p1", "asset_id": "a2", "assessment_stage": "SCRIPT", "text_inputs": ["kill all outsiders"]})
    assert r2.status_code == 200
    assert r2.json()["status"] == "BLOCKED"
    # incident created
    incs = boss_client.get("/api/v1/safety/findings")
    assert incs.status_code == 200
    # gate status
    gs = boss_client.get("/api/v1/safety/projects/p1/gate-status")
    assert gs.status_code == 200
    assert gs.json()["safety_status"] in ("BLOCKED",)
    # publishing clearance blocked
    pc = boss_client.post("/api/v1/safety/publishing/clearance", json={"project_id": "p1", "asset_id": "a2", "destination": "youtube"})
    assert pc.status_code == 200
    assert pc.json()["publishing_allowed"] is False
    # quarantine list
    q = boss_client.get("/api/v1/safety/quarantine")
    assert q.status_code == 200
    assert len(q.json()) >= 1
    # context: documentary not hard block
    r3 = boss_client.post("/api/v1/safety/assessments", json={"project_id": "p2", "asset_id": "a3", "assessment_stage": "SCRIPT", "text_inputs": ["documentary about hate speech prevention"]})
    assert r3.status_code == 200
    # should not be BLOCKED (context exempt lowers severity)
    assert r3.json()["status"] != "BLOCKED"
    # dashboard
    d = boss_client.get("/api/v1/safety/dashboard")
    assert d.status_code == 200
    # profanity warning
    r4 = boss_client.post("/api/v1/safety/assessments", json={"project_id": "p3", "asset_id": "a4", "assessment_stage": "METADATA", "text_inputs": ["title with shit word"]})
    assert r4.status_code == 200
    assert r4.json()["status"] in ("WARNING", "CLEAR")
