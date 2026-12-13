def test_script_intelligence_flow(boss_client):
    # brief
    b = boss_client.post("/api/v1/scripts/briefs", json={"topic": "Test topic", "content_mode": "FACTUAL_EDUCATIONAL"})
    assert b.status_code == 200
    bid = b.json()["id"]
    # source
    s = boss_client.post("/api/v1/scripts/sources", json={"source_title": "Src", "source_url": "https://example.com", "source_type": "OFFICIAL"})
    assert s.status_code == 200
    sid = s.json()["id"]
    # evidence
    e = boss_client.post(f"/api/v1/scripts/sources/{sid}/evidence", json={"strength": "STRONG"})
    assert e.status_code == 200
    eid = e.json()["id"]
    # claim
    c = boss_client.post("/api/v1/scripts/claims", json={"project_id": "p1", "claim_text": "Test claim"})
    assert c.status_code == 200
    cid = c.json()["id"]
    # link
    l = boss_client.post(f"/api/v1/scripts/claims/{cid}/evidence", json={"evidence_id": eid})
    assert l.status_code == 200
    # research plan
    rp = boss_client.post(f"/api/v1/scripts/{bid}/research-plan", json={"research_questions": ["q1"]})
    assert rp.status_code == 200
    # generate script
    sc = boss_client.post(f"/api/v1/scripts/{bid}/generate", json={"script_content": "Hello", "language": "en"})
    assert sc.status_code == 200
    script_id = sc.json()["id"]
    # scene
    scene = boss_client.post(f"/api/v1/scripts/{script_id}/scenes", json={"scene_number": 1, "narration": "Hi"})
    assert scene.status_code == 200
    scene_id = scene.json()["id"]
    # link scene claim
    sl = boss_client.post(f"/api/v1/scripts/scenes/{scene_id}/claims", json={"claim_id": cid})
    assert sl.status_code == 200
    # fact check
    fc = boss_client.post(f"/api/v1/scripts/{script_id}/fact-check", json={"status": "COMPLETED"})
    assert fc.status_code == 200
    fcid = fc.json()["id"]
    # finding
    f = boss_client.post(f"/api/v1/scripts/fact-check/{fcid}/findings", json={"finding_type": "PASS", "severity": "LOW"})
    assert f.status_code == 200
    # editorial
    ev = boss_client.post(f"/api/v1/scripts/{script_id}/evaluate", json={"evaluation_metrics": {"clarity": 0.9}})
    assert ev.status_code == 200
    # approve
    ap = boss_client.post(f"/api/v1/scripts/{script_id}/approve", json={"approval_status": "APPROVED"})
    assert ap.status_code == 200
    # readiness
    rd = boss_client.get(f"/api/v1/scripts/{script_id}/readiness")
    assert rd.status_code == 200
    # handover
    ho = boss_client.post(f"/api/v1/scripts/{script_id}/storyboard-handover")
    assert ho.status_code == 200
    # versions
    vs = boss_client.get(f"/api/v1/scripts/{bid}/versions")
    assert vs.status_code == 200
    # claims list
    cl = boss_client.get(f"/api/v1/scripts/{bid}/claims")
    assert cl.status_code == 200
    # get claim
    gc = boss_client.get(f"/api/v1/scripts/claims/{cid}")
    assert gc.status_code == 200
    # verify claim
    vc = boss_client.post(f"/api/v1/scripts/claims/{cid}/verify", json={"verification_status": "VERIFIED"})
    assert vc.status_code == 200
    # fact check get
    gfc = boss_client.get(f"/api/v1/scripts/{script_id}/fact-check")
    assert gfc.status_code == 200
    # evaluation get
    gev = boss_client.get(f"/api/v1/scripts/{script_id}/evaluation")
    assert gev.status_code == 200
    # get script
    gs = boss_client.get(f"/api/v1/scripts/{bid}/versions/1")
    assert gs.status_code == 200
    # evidence list
    gel = boss_client.get(f"/api/v1/scripts/{bid}/evidence")
    assert gel.status_code == 200
    # sources list
    gsl = boss_client.get(f"/api/v1/scripts/{bid}/sources")
    assert gsl.status_code == 200
    # get brief
    gb = boss_client.get(f"/api/v1/scripts/briefs/{bid}")
    assert gb.status_code == 200
    # patch brief
    pb = boss_client.patch(f"/api/v1/scripts/briefs/{bid}", json={"tone": "neutral"})
    assert pb.status_code == 200
    # request changes
    rc = boss_client.post(f"/api/v1/scripts/{script_id}/request-changes", json={})
    assert rc.status_code == 200
    # fact check run get
    gfr = boss_client.get(f"/api/v1/scripts/fact-check/{fcid}")
    assert gfr.status_code == 200
    # outline
    ol = boss_client.post(f"/api/v1/scripts/{bid}/outline", json={"outline": {"a": 1}})
    assert ol.status_code == 200
    # patch version
    pv = boss_client.patch(f"/api/v1/scripts/{bid}/versions/1", json={"status": "DRAFT"})
    assert pv.status_code == 200
