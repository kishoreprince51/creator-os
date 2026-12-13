# Phase 12 API Documentation

Base: `/api/v1/moderation`. Auth and workspace headers follow existing conventions.

- `POST /analyze-text` body: project_id, asset_id, stage, texts[], metadata,
  checksum, passport_id.
- `POST /analyze-media` adds transcript. Visual and audio status are reported.
- `POST /analyze` routes to text or media.
- `GET /runs`, `GET /runs/{id}`, `GET /findings`
- `POST /reviews` body: run_id, action, justification. Boss only. Actions:
  approve, reject, request_modification, false_positive, escalate, request_evidence.
- `POST /appeals` body: run_id, reason.
- `POST /remediation` body: run_id, remediation_type, instructions.
- `GET /policies`, `GET /platform-policies`
- `POST /platform-policies/verify` body: platform, version, effective_date. Boss only.
- `GET /dashboard`, `GET /audit`
- `POST /gate/check` body: project_id, asset_id, checksum, destination,
  passport_id, allow_boss_override.
