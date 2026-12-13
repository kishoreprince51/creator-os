# Release Authorization Contract

`POST /api/v1/releases/authorization/check`

Request:
```json
{
  "asset_id": "final-asset",
  "asset_version": 1,
  "checksum": "<sha256>",
  "destination": "youtube",
  "destination_account_id": "yt-1"
}
```

Response:
```json
{
  "authorized": false,
  "authorization_id": "...",
  "clearance_id": "...",
  "asset_id": "final-asset",
  "asset_version": 1,
  "expected_sha256": "<sha256>",
  "destination": "youtube",
  "destination_account_id": "yt-1",
  "decision": "DENIED",
  "blockers": ["APPROVAL_MISSING"],
  "evidence_package_id": null,
  "expires_at": null
}
```

Denied cases include no matching clearance, stale checksum, wrong destination or
account, blocked/review/unknown decision, missing or revoked approval and expiry.
A successful authorization expires after 15 minutes. Phase 14 must call this endpoint
before upload and must stop when `authorized` is false.
