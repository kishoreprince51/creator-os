# Phase 14 Test Report

Command: `pytest tests/test_publishing.py -q`

Result: 3 passed in 15.43 s.

These tests use a mock adapter. They do not prove a real platform upload.

Covered:
1. Campaign creation with a mock connected account.
2. Phase 13 authorization required before upload.
3. Mocked publish reaches PUBLISHED with a stored publication ID.
4. Verification reads the stored result.
5. Dashboard counts a published job.
6. A destination with no clearance is BLOCKED.
7. A wrong checksum is BLOCKED and no upload happens.
8. OAuth connect reports NOT_CONFIGURED without client credentials.
9. Capability registry marks `real_upload_tested` false.

Not covered:
- Any real platform API call.
- OAuth callback with a real provider.
- Token refresh or revocation.
- Schedule execution.
- Retry and cancellation.
- Worker restart.
- Full backend suite.
