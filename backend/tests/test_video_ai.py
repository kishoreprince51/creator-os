def test_video_ai_engines_and_hardware(boss_client):
    r = boss_client.get("/api/v1/video-ai/engines")
    assert r.status_code == 200
    names = {e["name"] for e in r.json()}
    assert {"helios", "consisid", "atas", "mocogan", "shortdeck", "short_video_creator", "open_director"} <= names
    h = boss_client.get("/api/v1/video-ai/hardware")
    assert h.status_code == 200
    assert "gpu" in h.json()


def test_video_ai_director_flow_is_fail_closed(boss_client):
    c = boss_client.post("/api/v1/video-ai/characters", json={
        "name": "Mira", "face_description": "short dark hair", "clothing": "blue jacket"})
    assert c.status_code == 200, c.text
    cid = c.json()["id"]
    sc = boss_client.post("/api/v1/video-ai/scenes", json={
        "name": "Rooftop", "environment_description": "city rooftop at dusk", "lighting": "warm"})
    assert sc.status_code == 200, sc.text
    sid = sc.json()["id"]
    p = boss_client.post("/api/v1/video-ai/projects", json={
        "title": "Solar Future", "topic": "solar power", "video_format": "youtube_shorts"})
    assert p.status_code == 200, p.text
    pid = p.json()["id"]
    script = boss_client.post(f"/api/v1/video-ai/projects/{pid}/script")
    assert script.status_code == 200 and "solar power" in script.json()["script"]
    board = boss_client.post(f"/api/v1/video-ai/projects/{pid}/storyboard")
    assert board.status_code == 200
    shots = board.json()["shots"]
    assert len(shots) >= 1
    shot_id = shots[0]["id"]
    ctx = boss_client.patch(f"/api/v1/video-ai/shots/{shot_id}/context", json={
        "character_ids": [cid], "scene_id": sid})
    assert ctx.status_code == 200
    gen = boss_client.post(f"/api/v1/video-ai/projects/{pid}/generate", json={"engine": "consisid"})
    assert gen.status_code == 200
    jobs = gen.json()["jobs"]
    assert jobs and all(j["status"].startswith("BLOCKED") for j in jobs)
    regen = boss_client.post(f"/api/v1/video-ai/shots/{shot_id}/regenerate", json={"engine": "consisid"})
    assert regen.status_code == 200
    assert regen.json()["status"].startswith("BLOCKED")
    tl = boss_client.post(f"/api/v1/video-ai/projects/{pid}/timeline")
    assert tl.status_code == 200
    assert tl.json()["status"] == "TIMELINE_INCOMPLETE"
