# Compliance Rule Matrix

| Check | Source | CLEAR | Blocking | Review/unknown |
|---|---|---|---|---|
| Rights | ComplianceAssessment | PASS | BLOCKED, open HIGH finding | NEEDS_REVIEW, PENDING |
| Safety | ModerationRun | PASS, PASS_WITH_RESTRICTIONS | BLOCK, RESTRICTED_ESCALATION, checksum mismatch | FLAG_FOR_REVIEW, INSUFFICIENT_EVIDENCE |
| Provenance | Passport + AssetHashRecord + C2PA | hash match, valid C2PA | hash missing/mismatch, invalid signature/binding | no C2PA -> obligation |
| Technical QA | ProductionRenderQAReport | PASS | FAIL | missing -> UNKNOWN |
| AI disclosure | Supplied disclosure record | no AI, or required fields present | - | missing fields -> NEEDS_REVIEW |
| Platform policy | Verified source + active version | CLEAR | - | unverified -> UNKNOWN |
| Account | DestinationAccountEligibility | AUTHORIZED + AVAILABLE | - | else UNKNOWN |

## Final decision
- Any BLOCKED -> BLOCKED.
- Any UNKNOWN -> UNKNOWN.
- Any NEEDS_REVIEW -> NEEDS_REVIEW.
- All clear -> AWAITING_BOSS_APPROVAL.
- Approval -> CLEARED or CLEARED_WITH_OBLIGATIONS.

A mandatory block cannot be approved. No score average is used.
