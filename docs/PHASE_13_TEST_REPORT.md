# Phase 13 Test Report

Command: `pytest tests/test_release.py -q`

Result: 4 passed in 18.65 s.

Covered:
1. Full clearance from real Phase 6 passport, Phase 12 moderation, hash record and QA.
2. Decision AWAITING_BOSS_APPROVAL.
3. Authorization denied before approval.
4. Approval then authorization allowed.
5. Mismatched checksum denied.
6. Wrong destination denied.
7. Evidence package JSON created with checksum.
8. Revoke invalidates approval and authorization.
9. Blocked clearance cannot be approved.
10. YouTube passes while Instagram stays UNKNOWN.
11. Revalidation catches a changed moderation decision and invalidates clearance.

Not covered:
- Rights BLOCKED path.
- Technical QA FAIL path.
- Real C2PA failure path.
- Real platform OAuth.
- Expiry over time.
- Full backend suite.
