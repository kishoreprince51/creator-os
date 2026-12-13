def test_model_intelligence_flow(boss_client):
    # create model
    m = boss_client.post("/api/v1/ai/models", json={"model_name": "TestModel", "capabilities": ["text_generation"], "availability_status": "AVAILABLE"})
    assert m.status_code == 200
    mid = m.json()["id"]
    # license unknown by default
    lic = boss_client.post(f"/api/v1/ai/models/{mid}/licenses", json={"license_name": "Unknown", "commercial_use_status": "UNKNOWN"})
    assert lic.status_code == 200
    # provider
    p = boss_client.post("/api/v1/ai/providers", json={"provider_name": "TestProv", "provider_type": "local", "status": "AVAILABLE", "enabled_by_boss": "true"})
    assert p.status_code == 200
    pid = p.json()["id"]
    # health/test connection
    h = boss_client.post(f"/api/v1/ai/providers/{pid}/health")
    assert h.status_code == 200
    tc = boss_client.post(f"/api/v1/ai/providers/{pid}/test-connection")
    assert tc.status_code == 200
    # dataset
    ds = boss_client.post("/api/v1/ai/datasets", json={"dataset_name": "ds1", "license": "CC0", "approval_status": "APPROVED"})
    assert ds.status_code == 200
    # benchmark
    b = boss_client.post("/api/v1/ai/benchmarks", json={"model_id": mid, "provider_id": pid, "benchmark_type": "text"})
    assert b.status_code == 200
    bid = b.json()["id"]
    rr = boss_client.post(f"/api/v1/ai/benchmarks/{bid}/result", json={"metrics": {"latency": 1.2}, "status": "COMPLETED"})
    assert rr.status_code == 200
    # routing: no eligible model because license UNKNOWN -> no eligible
    rp = boss_client.post("/api/v1/ai/routing/resolve", json={"required_capability": "text_generation"})
    assert rp.status_code == 200
    assert rp.json()["selected_model_id"] is None
    # update license to verified
    boss_client.post(f"/api/v1/ai/models/{mid}/licenses", json={"license_name": "Apache-2.0", "commercial_use_status": "COMMERCIAL_USE_ALLOWED_VERIFIED"})
    # now routing should select
    rp2 = boss_client.post("/api/v1/ai/routing/resolve", json={"required_capability": "text_generation"})
    assert rp2.status_code == 200
    assert rp2.json()["selected_model_id"] == mid
    # job
    job = boss_client.post("/api/v1/ai/jobs", json={"model_id": mid, "provider_id": pid, "estimated_cost": 1.0})
    assert job.status_code == 200
    jid = job.json()["id"]
    gj = boss_client.get(f"/api/v1/ai/jobs/{jid}")
    assert gj.status_code == 200
    assert gj.json()["status"] == "CREATED"
    cj = boss_client.post(f"/api/v1/ai/jobs/{jid}/cancel")
    assert cj.status_code == 200
    # usage
    u = boss_client.post("/api/v1/ai/usage", json={"provider_id": pid, "model_id": mid, "actual_cost": 0.5})
    assert u.status_code == 200
    lu = boss_client.get("/api/v1/ai/usage")
    assert lu.status_code == 200
    # hardware
    dh = boss_client.post("/api/v1/ai/hardware/detect")
    assert dh.status_code == 200
    lh = boss_client.get("/api/v1/ai/hardware")
    assert lh.status_code == 200
    # cost estimate
    ce = boss_client.get("/api/v1/ai/cost-estimates?units=10&unit_cost=0.1")
    assert ce.status_code == 200
    assert ce.json()["estimated_cost"] == 1.0
    # dashboard
    d = boss_client.get("/api/v1/ai/dashboard")
    assert d.status_code == 200
    assert d.json()["models_total"] >= 1
