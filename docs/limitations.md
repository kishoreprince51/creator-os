# Known limitations (Phase 1)

- Only Manager Agent is implemented. Other agents are registered but inactive.
- No real media processing, video generation, publishing, or analytics.
- Celery worker not wired; task execution is synchronous planning only.
- Redis optional; health reports degraded when unavailable.
- Default uses SQLite for local dev; Postgres recommended for production.
- No user registration; only default Boss account.
- No rate limiting enforcement beyond config.
- Frontend is basic and not production-hardened.
