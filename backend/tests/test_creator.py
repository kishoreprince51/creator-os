def test_creator_project_flow(boss_client):
    r = boss_client.post("/api/v1/creator/projects", json={"title": "Test", "topic": "AI video", "target_duration": 30})
    assert r.status_code == 200
    pid = r.json()["id"]
    # brief
    b = boss_client.post(f"/api/v1/creator/projects/{pid}/brief", json={})
    assert b.status_code == 200
    # approve
    a = boss_client.post(f"/api/v1/creator/projects/{pid}/brief/approve")
    assert a.status_code == 200
    # script
    s = boss_client.post(f"/api/v1/creator/projects/{pid}/scripts/generate", json={"style": "short"})
    assert s.status_code == 200
    # storyboard
    sb = boss_client.post(f"/api/v1/creator/projects/{pid}/storyboards/generate")
    assert sb.status_code == 200
    # models
    m = boss_client.get("/api/v1/creator/models")
    assert m.status_code == 200
    # voiceover
    v = boss_client.post("/api/v1/creator/voiceovers/generate", json={"text": "Hello"})
    assert v.status_code == 200
    assert v.json()["status"] in ("COMPLETED", "QUEUED")
    # package
    p = boss_client.get(f"/api/v1/creator/projects/{pid}/package")
    assert p.status_code == 200
