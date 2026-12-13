# PHASE 16 — SECURITY AUDIT

## 1. Method

Threat-model-driven review of backend FastAPI, frontend Next.js, auth, file uploads, media processing, agent permissions, release gate, OAuth publishing.

## 2. Findings

| ID | Severity | Area | Finding | Status |
|---|---|---|---|---|
| SEC-01 | HIGH | Workers | No isolated worker process; media processing runs in API process. | Open |
| SEC-02 | HIGH | Config | Default SECRET_KEY previously accepted in production. | Mitigated (validation added) |
| SEC-03 | MEDIUM | CORS | Wildcard CORS not validated. | Mitigated (validation added) |
| SEC-04 | MEDIUM | Auth | Session tokens stored in cookies without explicit secure/samesite attributes in code (FastAPI default). | Open (document) |
| SEC-05 | MEDIUM | Uploads | File signature validation relies on service; needs verification of magic bytes. | Partial |
| SEC-06 | MEDIUM | SSRF | Research connectors fetch external URLs; SSRF guards partial. | Partial |
| SEC-07 | LOW | Errors | Global exception handler hides details; request_id returned. | Acceptable |
| SEC-08 | LOW | Lint | 460 lint errors include `any` types reducing type safety. | Open |
| SEC-09 | INFORMATIONAL | Dependencies | Vulnerability scanning not run locally; CI includes trufflehog. | Open |

## 3. OWASP Top 10 coverage

- A01 Broken Access Control: workspace membership checked in `get_workspace_id`; role checks via `require_boss`. PARTIAL (agent permissions scoped by registry).
- A02 Cryptographic Failures: bcrypt password hashing; JWT HS256. SECRET_KEY validated in prod.
- A03 Injection: SQLAlchemy ORM used; no raw SQL interpolation found in routers. PASS (spot check).
- A04 Insecure Design: release gate mandatory in code. PARTIAL (worker isolation missing).
- A05 Security Misconfiguration: DEBUG default true; validated in prod. CORS validated.
- A06 Vulnerable Components: not scanned locally. OPEN.
- A07 Auth Failures: token expiry 24h; logout endpoint present. PARTIAL (no lockout).
- A08 Data Integrity: checksums in provenance. PARTIAL.
- A09 Logging: structured request IDs. PARTIAL (no central log aggregation).
- A10 SSRF: partial guards in research connectors.

## 4. Media processing security

- File size/duration limits: configured in media validation service (verify).
- Subprocess handling: FFmpeg invoked via service; verify no shell interpolation. PARTIAL.
- Temp directory cleanup: verify. PARTIAL.
- Isolation: NOT implemented (no separate worker).

## 5. Secrets management

- Secrets stored in env vars; `.env` gitignored.
- No production secrets committed (verified by trufflehog in CI).
- Rotation procedures documented in runbook (manual).

## 6. Unresolved risks

- No isolated media worker.
- No account lockout/rate-limit on auth (rate limit global).
- No CSRF token (cookie-based auth; SameSite not explicitly set).
- Dependency CVE scan not performed.

## 7. Conclusion

No CRITICAL unresolved findings from code review. HIGH finding SEC-01 (worker isolation) remains. Status: STAGING_ONLY.
