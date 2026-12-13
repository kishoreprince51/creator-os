# PHASE 16 — MONITORING AND ALERTS

## Available

- `/health` (API liveness)
- `/ready` (DB + Redis)
- `/api/v1/dashboard/health` (components: DB, Redis, worker (derived), agent)

## Required (not implemented)

- Structured JSON logging with request/trace IDs (request ID exists via middleware).
- Metrics endpoint (Prometheus) — NOT implemented.
- Alerting (email/Telegram) — NOT implemented.
- Log aggregation — NOT configured.

## Tracked metrics (target)

API availability, latency, error rate, auth failures, DB health, queue depth, worker health, failed tasks, storage usage, rendering duration, provider availability, business workflow failures.
