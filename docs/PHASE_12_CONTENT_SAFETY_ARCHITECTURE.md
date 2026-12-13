# Phase 12 Content Safety Architecture

Phase 12 extends the Phase 6 safety extension. It does not replace it.

## Layers
- `models/safety.py`: Phase 6 tables plus Phase 12 moderation, platform policy,
  gate and audit tables.
- `services/moderation.py`: policy seed, text and transcript analysis, context
  evaluation, decisions, human review, appeals, remediation, gate, audit.
- `routers/moderation.py`: `/api/v1/moderation/*`.
- `frontend/(app)/safety`: Safety Control Center.
- `agents/manager.py`: adds a `MODERATION_CHECK` subtask for safety and publish
  instructions.

## Enforced flow
```
text or transcript
 -> policy rules (Stage A)
 -> context signals (Stage E)
 -> severity and decision (Stage F)
 -> human review or restricted escalation
 -> final render run
 -> publishing gate (safety + platform + provenance)
```

## Implemented
- Deterministic rule engine with 14 categories and context handling.
- Text, metadata and transcript moderation.
- Hard block for CSM and dangerous instructions.
- Restricted escalation with incident and quarantine.
- Human review, appeal, remediation records.
- Platform policy sources marked `NOT_VERIFIED` until Boss verification.
- Server-side publishing gate with fail-closed checks.
- Audit events.

## Not implemented
- AI text classifier. No moderation model or provider is configured.
- Visual moderation. `NOT_CONFIGURED`.
- Audio moderation beyond transcript. `NOT_CONFIGURED`.
- Automatic platform policy fetching. A person must verify.
- Publishing execution. The gate API exists; no publisher runs yet.
