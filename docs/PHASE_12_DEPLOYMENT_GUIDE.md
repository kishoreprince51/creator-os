# Phase 12 Deployment Guide

1. Run `alembic upgrade head`.
2. The first moderation call seeds policy 1.0 and three unverified platform sources.
3. A Boss must verify each platform policy version before a gate can pass for it.
4. No moderation model, API key or provider is required. The engine is local rules.
5. To add a model provider later, register it and update run provider fields.
6. Keep the API behind the existing authenticated proxy. Do not expose it publicly.
7. Monitor `moderation_audit_events` and `moderation_gate_events`.
8. A publishing service must call `POST /moderation/gate/check` before every upload
   and must refuse when `publishing_allowed` is false.
