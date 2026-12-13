# Phase 13 Security Review

- Workspace filter on all clearance reads and writes.
- Boss role required for evaluate, approve, reject, revoke and revalidate.
- Checksum is required and compared server-side.
- Authorization is bound to asset, version, checksum, destination and account.
- Approval is a separate record bound to the same five values.
- Authorization expires after 15 minutes.
- Blocked, unknown and review states cannot be approved.
- Revocation sets approvals to revoked and clearance to INVALIDATED.
- Evidence packages contain references only. No tokens, keys or secrets.
- Evidence file names use clearance UUIDs under the media root.
- Audit events record evaluate, approve, reject, revoke and authorization decisions.

## Gaps
No rate limiting. No signed evidence index. No second approver. No PDF writer.
Service failure returns HTTP 400/500, which fails closed.
