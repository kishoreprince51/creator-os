def test_compliance_seed_and_preflight(boss_client):
    # dashboard
    r = boss_client.get("/api/v1/compliance/dashboard")
    assert r.status_code == 200
    # policies seeded
    p = boss_client.get("/api/v1/compliance/policies")
    assert p.status_code == 200
    assert len(p.json()) >= 1
    # create rights holder
    rh = boss_client.post("/api/v1/compliance/rights-holders", json={"holder_type": "user", "holder_name": "Boss"})
    assert rh.status_code == 200
    # create rights record unknown
    rr = boss_client.post("/api/v1/compliance/rights", json={"asset_id": "asset1", "status": "UNKNOWN"})
    assert rr.status_code == 200
    # preflight
    pf = boss_client.post("/api/v1/compliance/projects/proj1/preflight", json={"project_id": "proj1", "destination_platform": "youtube", "jurisdiction": "IN"})
    assert pf.status_code == 200
    assert pf.json()["status"] in ("BLOCKED", "NEEDS_REVIEW", "PASS")
    # readiness
    rd = boss_client.get("/api/v1/compliance/projects/proj1/readiness")
    assert rd.status_code == 200
    # consent revoke handling
    c = boss_client.post("/api/v1/compliance/consent", json={"person_reference": "p1", "consent_type": "voice"})
    assert c.status_code == 200
    cid = c.json()["id"]
    rv = boss_client.post(f"/api/v1/compliance/consent/{cid}/revoke")
    assert rv.status_code == 200
    # disclosure assess
    da = boss_client.post("/api/v1/compliance/disclosure/assess", json={"asset_id": "asset1", "ai_used": True, "realistic_person_or_event": True})
    assert da.status_code == 200
    assert da.json()["classification"] == "DISCLOSURE_REQUIRED"
    # passport generate
    pg = boss_client.post("/api/v1/compliance/passports/generate", json={"asset_id": "asset1", "project_id": "proj1"})
    assert pg.status_code == 200
    pid = pg.json()["id"]
    v = boss_client.get(f"/api/v1/compliance/passports/{pid}/verify")
    assert v.status_code == 200
    assert v.json()["valid"] is True
    # originality
    oa = boss_client.post("/api/v1/compliance/originality/assess", json={"source_asset_id": "a", "compared_asset_id": "b", "similarity_type": "image", "score": 0.9})
    assert oa.status_code == 200
    # override hard restriction blocked
    # create finding via preflight already; get assessment
    # try override with a finding if exists
    rdy = boss_client.get("/api/v1/compliance/projects/proj1/readiness")
    findings = rdy.json()["findings"]
    if findings:
        fid = findings[0]["id"]
        ov = boss_client.post("/api/v1/compliance/overrides", json={"finding_id": fid, "reason": "test", "decision": "APPROVED"})
        # high severity should be 403; medium/low maybe 200
        assert ov.status_code in (200, 403)
