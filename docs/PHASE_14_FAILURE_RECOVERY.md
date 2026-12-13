# Failure Recovery

- Authorization failure: job `BLOCKED`, no upload.
- Missing account credential: job `FAILED` with `ACCOUNT_NOT_CONNECTED`.
- Missing media: `FAILED` with `MEDIA_NOT_FOUND`.
- Checksum mismatch: `BLOCKED` with `CHECKSUM_MISMATCH`.
- Adapter not configured: `FAILED` with `NOT_CONFIGURED`.
- Upload exception: `FAILED` with `UPLOAD_ERROR`.
- No publication confirmation: `AWAITING_USER_ACTION`; verification says
  `UNKNOWN_STATUS`.
- Retry is limited by `max_retries` and only for FAILED, BLOCKED or UNKNOWN_STATUS.
- Duplicate jobs are prevented by a unique idempotency key per campaign destination.
- Schedules lock rows before running. A restart leaves `RUNNING` rows for inspection.
- Retry of an ambiguous publication is not automatic.

Not implemented: worker leases, crash recovery resume from a partial upload, automatic
backoff with jitter, and provider-specific upload reconciliation.
