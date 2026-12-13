# Phase 13 Release Clearance Architecture

```
Boss -> Release Readiness Center -> /api/v1/releases
          -> Release Clearance Orchestrator
             -> Rights adapter (Phase 6 ComplianceAssessment)
             -> Safety adapter (Phase 12 ModerationRun)
             -> Provenance adapter (Phase 11 Passport, hash, C2PA)
             -> Technical QA adapter (Phase 10 QA report)
             -> AI disclosure adapter
             -> Platform policy adapter (Phase 12 registry)
             -> Destination account adapter
          -> destination result
          -> Boss approval
          -> evidence package
          -> short-lived authorization
```

Each clearance binds to one asset ID, version, SHA-256, destination and account.
A different file with the same name does not match.

## Files
- `backend/app/models/release.py`
- `backend/app/services/release.py`
- `backend/app/routers/release.py`
- `backend/tests/test_release.py`
- `frontend/src/app/(app)/releases/page.tsx`

## Reused systems
Phase 6 rights, Phase 10 QA, Phase 11 passport and hashes, Phase 12 moderation and
platform policies. No data is copied; only references and item snapshots are stored.

## Not built
No real platform API call, no OAuth token storage, no PDF writer, no publisher.
