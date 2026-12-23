# Security Verification Report

Date: 2026-12-16

## Probe result

- 17 of 23 checks passed.
- Failed checks: upload role responses, rate limiting, security headers, and dashboard health latency.

## Verified

- Unauthenticated access is rejected.
- Invalid tokens are rejected.
- Wrong passwords are rejected.
- Setup is disabled after the first admin.
- Boss and viewer roles are enforced.
- Workspace isolation returns 404 for unknown workspaces.
- Bad upload extensions and MIME mismatches are rejected.
- Media path traversal returns 404.
- Logout works.

## Open issues

- Rate limiting is configured but not enforced.
- No security headers are returned.
- Dashboard health took 8.19 s.
- OpenAPI is public.
- No login or logout UI is exposed; access uses loopback auto-login.

## Conclusion

Security controls are partial. The application is suitable for local and staging use, not public production.
