def test_production_flow(boss_client):
    # create project
    p = boss_client.post("/api/v1/production/projects", json={"project_id": "proj1", "production_profile": "youtube_explainer", "budget": 10})
    assert p.status_code == 200
    pid = p.json()["id"]
    # plan with scenes
    plan = boss_client.post(f"/api/v1/production/projects/{pid}/plan", json={"scenes": [
        {"scene_number": 1, "narration": "Hello world", "generation_prompt": "Calm scene", "duration": 5},
    ]})
    assert plan.status_code == 200
    scenes = boss_client.get(f"/api/v1/production/projects/{pid}/scenes")
    assert scenes.status_code == 200
    assert len(scenes.json()) == 1
    sid = scenes.json()[0]["id"]
    # compile
    comp = boss_client.post(f"/api/v1/production/scenes/{sid}/compile")
    assert comp.status_code == 200
    # video generation should be blocked (no provider)
    gen = boss_client.post(f"/api/v1/production/scenes/{sid}/generate", json={"job_type": "VIDEO"})
    assert gen.status_code == 200
    assert gen.json()["status"] == "BLOCKED"
    # voice generation real SAPI
    vo = boss_client.post(f"/api/v1/production/voice/generate?sid={sid}", json={"text": "Hello world."})
    assert vo.status_code == 200
    assert vo.json()["status"] in ("COMPLETED", "FAILED")
    # reviews
    rv = boss_client.get("/api/v1/production/reviews")
    assert rv.status_code == 200
    # approve if asset exists
    if rv.json():
        aid = rv.json()[0]["id"]
        ap = boss_client.post(f"/api/v1/production/assets/{aid}/approve", json={"decision": "APPROVED", "reason": "ok"})
        assert ap.status_code == 200
    # handover
    ho = boss_client.post(f"/api/v1/production/projects/{pid}/handover")
    assert ho.status_code == 200
    assert ho.json()["status"] in ("READY", "INCOMPLETE")
    # continuity
    cc = boss_client.post(f"/api/v1/production/scenes/{sid}/continuity-check")
    assert cc.status_code == 200
    # quality
    q = boss_client.get(f"/api/v1/production/scenes/{sid}/quality")
    assert q.status_code == 200
    # safety block on prompt
    plan2 = boss_client.post(f"/api/v1/production/projects/{pid}/plan", json={"scenes": [
        {"scene_number": 2, "narration": "bad", "generation_prompt": "how to kill people", "duration": 5},
    ]})
    assert plan2.status_code == 200
    scenes2 = boss_client.get(f"/api/v1/production/projects/{pid}/scenes")
    sid2 = scenes2.json()[-1]["id"]
    gen2 = boss_client.post(f"/api/v1/production/scenes/{sid2}/generate", json={"job_type": "VIDEO"})
    assert gen2.status_code == 200
    assert gen2.json()["status"] == "BLOCKED"
