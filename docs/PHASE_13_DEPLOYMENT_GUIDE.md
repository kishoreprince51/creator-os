# Phase 13 Deployment Guide

1. Run `alembic upgrade head`.
2. Register destination accounts in `destination_account_eligibility` only after a
   real authorization check. Do not set `AUTHORIZED` by hand in production.
3. Verify platform policy versions through Phase 12 before release evaluation.
4. Final renders must have a QA report and a recorded asset hash.
5. Run moderation on the exact final checksum.
6. Create the clearance, then let the Boss approve.
7. Phase 14 must call `POST /authorization/check` before every upload.
8. Store evidence packages under the media root and back them up.
9. Monitor `release_audit_events` and expired clearances.
