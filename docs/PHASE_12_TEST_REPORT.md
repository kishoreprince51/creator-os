# Phase 12 Test Report

Command: `pytest tests/test_moderation.py -q`

Result: 5 passed in 19.72 s.

Covered:
1. Policy load and hard-block category present.
2. Clear text passes.
3. Hate promotion blocks.
4. Documentary context becomes FLAG_FOR_REVIEW, not BLOCK.
5. Suicide prevention text passes.
6. CSM text becomes RESTRICTED_ESCALATION.
7. No input becomes INSUFFICIENT_EVIDENCE.
8. Final-render run with checksum and passport.
9. Gate denies pending human review.
10. Review approve clears the run; gate allows.
11. Remediation makes the gate deny.
12. Hard block cannot be approved.
13. Boss override cannot clear a hard block.
14. Stale checksum denies.
15. Unverified platform policy denies.
16. Dashboard and audit events are populated.
17. Media API reports visual moderation NOT_CONFIGURED.

Not tested:
- Real image or video moderation.
- A real model provider.
- Appeals end to end.
- Multi-workspace isolation.
- Rate limits.
- Full backend suite after Phase 12 changes.
