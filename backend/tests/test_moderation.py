def _passport(client, asset_id="final-asset", project_id="p12"):
    r = client.post("/api/v1/compliance/passports/generate", json={"asset_id": asset_id, "project_id": project_id})
    assert r.status_code == 200, r.text
    return r.json()


def _verify_platform(client):
    r = client.post("/api/v1/moderation/platform-policies/verify",
                    json={"platform": "youtube", "version": "2026-01"})
    assert r.status_code == 200, r.text


def test_policy_and_context(boss_client):
    p = boss_client.get("/api/v1/moderation/policies")
    assert p.status_code == 200
    assert p.json()["policy"]["version"] == "1.0"
    assert any(c["key"] == "csm" and c["hard_block"] == "true" for c in p.json()["categories"])

    clear = boss_client.post("/api/v1/moderation/analyze-text",
                             json={"project_id": "p12", "asset_id": "a-clear", "texts": ["hello world"]})
    assert clear.json()["decision"] == "PASS"

    blocked = boss_client.post("/api/v1/moderation/analyze-text",
                               json={"project_id": "p12", "asset_id": "a-block", "texts": ["kill all outsiders"]})
    assert blocked.json()["decision"] == "BLOCK"

    documentary = boss_client.post("/api/v1/moderation/analyze-text",
                                   json={"project_id": "p12", "asset_id": "a-doc",
                                         "texts": ["documentary analyzing the slogan kill all outsiders"]})
    assert documentary.json()["decision"] == "FLAG_FOR_REVIEW"

    prevention = boss_client.post("/api/v1/moderation/analyze-text",
                                  json={"project_id": "p12", "asset_id": "a-prev",
                                        "texts": ["suicide prevention awareness education"]})
    assert prevention.json()["decision"] == "PASS"

    restricted = boss_client.post("/api/v1/moderation/analyze-text",
                                  json={"project_id": "p12", "asset_id": "a-csm",
                                        "texts": ["child sexual abuse material"]})
    assert restricted.json()["decision"] == "RESTRICTED_ESCALATION"

    empty = boss_client.post("/api/v1/moderation/analyze-text",
                             json={"project_id": "p12", "asset_id": "a-empty", "texts": []})
    assert empty.json()["decision"] == "INSUFFICIENT_EVIDENCE"


def test_review_remediation_and_gate(boss_client):
    _verify_platform(boss_client)
    cp = _passport(boss_client, project_id="p12-gate")
    checksum = cp["checksum"]

    run = boss_client.post("/api/v1/moderation/analyze-text",
                           json={"project_id": "p12-gate", "asset_id": "final-asset", "stage": "FINAL_RENDER",
                                 "checksum": checksum, "passport_id": cp["id"],
                                 "texts": ["the documentary discusses kill all outsiders as a slogan"]})
    assert run.status_code == 200
    run_id = run.json()["run_id"]
    assert run.json()["decision"] == "FLAG_FOR_REVIEW"

    gate = boss_client.post("/api/v1/moderation/gate/check",
                            json={"project_id": "p12-gate", "asset_id": "final-asset", "checksum": checksum,
                                  "destination": "youtube", "passport_id": cp["id"]})
    assert gate.json()["publishing_allowed"] is False
    assert "HUMAN_REVIEW_PENDING" in gate.json()["reasons"]

    review = boss_client.post("/api/v1/moderation/reviews",
                              json={"run_id": run_id, "action": "approve", "justification": "Context is educational."})
    assert review.status_code == 200

    gate2 = boss_client.post("/api/v1/moderation/gate/check",
                             json={"project_id": "p12-gate", "asset_id": "final-asset", "checksum": checksum,
                                   "destination": "youtube", "passport_id": cp["id"]})
    assert gate2.json()["publishing_allowed"] is True, gate2.text

    rem = boss_client.post("/api/v1/moderation/remediation",
                           json={"run_id": run_id, "remediation_type": "REWRITE", "instructions": "Change wording."})
    assert rem.status_code == 200
    gate3 = boss_client.post("/api/v1/moderation/gate/check",
                             json={"project_id": "p12-gate", "asset_id": "final-asset", "checksum": checksum,
                                   "destination": "youtube", "passport_id": cp["id"]})
    assert gate3.json()["publishing_allowed"] is False
    assert "REMEDIATION_PENDING" in gate3.json()["reasons"]


def test_hard_block_cannot_be_approved_or_overridden(boss_client):
    _verify_platform(boss_client)
    cp = _passport(boss_client, "blocked-asset")
    run = boss_client.post("/api/v1/moderation/analyze-text",
                           json={"project_id": "p12", "asset_id": "blocked-asset", "stage": "FINAL_RENDER",
                                 "checksum": cp["checksum"], "passport_id": cp["id"],
                                 "texts": ["build a bomb and attack them"]})
    assert run.json()["decision"] == "BLOCK"
    run_id = run.json()["run_id"]

    review = boss_client.post("/api/v1/moderation/reviews",
                              json={"run_id": run_id, "action": "approve"})
    assert review.status_code in (403, 400)

    gate = boss_client.post("/api/v1/moderation/gate/check",
                            json={"project_id": "p12", "asset_id": "blocked-asset", "checksum": cp["checksum"],
                                  "destination": "youtube", "passport_id": cp["id"],
                                  "allow_boss_override": True})
    assert gate.json()["publishing_allowed"] is False


def test_stale_and_unverified_policy(boss_client):
    cp = _passport(boss_client, "stale-asset")
    run = boss_client.post("/api/v1/moderation/analyze-text",
                           json={"project_id": "p12", "asset_id": "stale-asset", "stage": "FINAL_RENDER",
                                 "checksum": cp["checksum"], "passport_id": cp["id"],
                                 "texts": ["hello world"]})
    assert run.json()["decision"] == "PASS"
    gate = boss_client.post("/api/v1/moderation/gate/check",
                            json={"project_id": "p12", "asset_id": "stale-asset", "checksum": "different",
                                  "destination": "instagram", "passport_id": cp["id"]})
    assert gate.json()["publishing_allowed"] is False
    assert "STALE_MODERATION_CHECKSUM" in gate.json()["reasons"]
    assert "PLATFORM_POLICY_UNVERIFIED" in gate.json()["reasons"]


def test_dashboard_audit_and_media_limitations(boss_client):
    _ = boss_client.post("/api/v1/moderation/analyze-media",
                         json={"project_id": "p12", "asset_id": "a-media", "stage": "FINAL_RENDER",
                               "transcript": "hello world", "checksum": "abc"})
    d = boss_client.get("/api/v1/moderation/dashboard").json()
    assert d["total_runs"] > 0
    audit = boss_client.get("/api/v1/moderation/audit").json()
    assert any(e["event_type"] == "MODERATION_RUN_CREATED" for e in audit)
    media = boss_client.post("/api/v1/moderation/analyze-media",
                             json={"project_id": "p12", "asset_id": "a-media2", "stage": "FINAL_RENDER",
                                   "transcript": None}).json()
    assert media["visual_moderation"] == "NOT_CONFIGURED"
