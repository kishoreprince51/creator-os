# PHASE 16 — INCIDENT RESPONSE

## Emergency controls (server-side)

- Pause all agents: `POST /api/v1/agents/pause-all`.
- Resume: `POST /api/v1/agents/resume-all`.
- Block releases via Phase 13 revoke.
- Disable integrations via integrations router.

## Categories

Security breach, credential compromise, unauthorized publication, content safety failure, rights complaint, data loss, outage, storage failure, AI misuse, unexpected paid usage.

## Procedure

1. Detect via monitoring/alerts.
2. Pause affected services.
3. Inspect audit trail.
4. Revoke compromised credentials.
5. Notify Boss.
6. Recover and verify.
7. Resume after checks.

Frontend-only pause is insufficient; controls are enforced server-side via API.
