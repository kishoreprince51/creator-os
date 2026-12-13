# PHASE 16 — DISASTER RECOVERY

## Scenarios

1. Database corruption: restore from backup; verify integrity.
2. Accidental deletion: restore from backup.
3. Object storage failure: restore media from backup; passports from DB.
4. Worker failure: N/A (no worker process yet); restart API.
5. Redis failure: app degrades; health reports unhealthy.
6. Lost credentials: rotate SECRET_KEY (invalidates sessions); re-run bootstrap.
7. Expired OAuth: reconnect accounts via publishing UI.
8. Damaged media: re-upload original; re-run analysis.
9. Failed deployment: rollback container image.
10. Compromised signing key: revoke signer, re-sign assets.

## Status

Runbooks documented. Live DR test: NOT performed (BLOCKED).
