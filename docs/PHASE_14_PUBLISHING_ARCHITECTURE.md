# Phase 14 Publishing Architecture

```
Boss -> Publishing Center -> /api/v1/publishing
  -> Publishing Engine
     -> Phase 13 authorization check
     -> media checksum check
     -> Platform adapter
     -> upload result
     -> processing/publication state
     -> verification record
  -> independent job per destination
```

## Components built
- Account and OAuth session service.
- Encrypted credential store.
- Campaign and destination composer.
- Independent publishing jobs with a persistent state machine.
- Platform adapter registry for YouTube, Instagram and TikTok.
- Scheduler with due-job processing.
- Retry, cancel, reconcile and verify.
- Notifications and audit events.
- Publishing Center at `/publishing`.

## Reused
Phase 13 authorization, Phase 11 asset and passport data, existing notification
and audit systems.

## Critical behavior
A job first asks Phase 13 for authorization. If that fails, the job is `BLOCKED`
and no adapter call happens. A successful HTTP upload is not treated as publication.
Only a stored platform publication ID marks a job `PUBLISHED`.
