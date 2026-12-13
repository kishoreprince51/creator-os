# Phase 14 Deployment Guide

1. Run `alembic upgrade head`.
2. Set platform client IDs and secrets in the server environment.
3. Configure callback URLs at each platform.
4. Complete app review or audit.
5. Connect accounts through the OAuth endpoint.
6. Add Phase 13 destination eligibility only after real authorization evidence.
7. Approve campaigns before submit.
8. Run the scheduler from a worker. Do not call it from the browser in production.
9. Monitor job states, `NOT_CONFIGURED` failures and unknown statuses.
10. Never treat an upload response as publication without a stored platform ID.
