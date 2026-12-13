# Phase 12 Threat Model

| Threat | Control | Residual risk |
|---|---|---|
| Prompt injection in transcript | Treated as text; no execution; rules only | Model-based injection untested |
| Unauthorized review | Review API requires Boss role | No separate reviewer role yet |
| Workspace data leak | All queries filter workspace ID | Shared policy rows are global |
| Hard-block bypass | Server gate checks decision; override refused for S4 | Direct DB edit |
| Stale approval | Checksum comparison and stage check | Checksum is optional input |
| Missing provenance | Gate fails when no passport exists | Passport may be old |
| Sensitive data in reports | Privacy, CSM and sexual evidence redacted | Other categories may contain text |
| Illegal material handling | CSM goes to restricted escalation; no review queue | No legal reporting workflow |
| Service failure becomes PASS | No input returns INSUFFICIENT_EVIDENCE | Rule engine crash returns 500 |
| Path traversal | No moderation file path input | Media moderation not implemented |
| Rate limiting | Not configured | API abuse possible |
| Malware scanning | Not configured | Uploads are not scanned |
| Platform rule invention | Sources not verified; gate denies | Boss can verify a false rule |

A keyword hit is not proof of intent. A PASS is not proof of safety.
