def test_storyboard_duration_parsing():
    from app.services.creator import _parse_duration
    assert _parse_duration("3s") == 3.0
    assert _parse_duration("4.5 sec") == 4.5
    assert _parse_duration("1.5 min") == 90.0
    assert _parse_duration("5") == 5.0
    assert _parse_duration(7) == 7.0
    assert _parse_duration(None) == 5.0
    assert _parse_duration("long") == 5.0


def test_model_list_answers_are_normalised():
    from app.services.creator import _as_dict
    assert _as_dict({"a": 1}) == {"a": 1}
    out = _as_dict([{"narration": "Hello"}, {"text": "world"}], "T")
    assert out["title"] == "T"
    assert out["narration"] == "Hello world"
    assert out["sections"] == [{"narration": "Hello"}, {"text": "world"}]
    assert _as_dict("plain text", "T") == {"title": "T", "raw": "plain text"}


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
