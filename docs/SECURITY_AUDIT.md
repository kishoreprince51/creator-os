# Security Audit

Date: 2026-12-16

## 1. Summary

Security probe result: 17 of 23 checks passed. Authentication and role checks work. Rate limiting is configured but not enforced. No security headers are returned. Dashboard health is slow.

## 2. Authentication

- Login requires email and password.
- Invalid token is rejected with 401.
- Wrong password is rejected with 401.
- Setup is disabled after the first admin exists.
- Loopback auto-login at `/auth/local` is used for desktop access.
- No login or logout UI is exposed in the tested frontend.

## 3. Authorization

- Boss-only endpoints reject a viewer with 403.
- Viewer can read projects in their workspace.
- Workspace isolation returns 404 for an unknown workspace.
- Upload endpoints require the boss role.

## 4. Input and file handling

- Bad file extension is rejected with 400.
- MIME mismatch is rejected with 400.
- Media content path traversal returns 404.
- Upload size limit is configurable through `MEDIA_MAX_UPLOAD_BYTES`.

## 5. Rate limiting

- `RATE_LIMIT_PER_MINUTE` exists in config.
- The setting is not enforced in the tested routes.
- Probe sent 130 requests and all returned 200.

## 6. Security headers

No security headers were returned in the tested response:
- No `X-Content-Type-Options`
- No `X-Frame-Options`
- No `Content-Security-Policy`
- No `Strict-Transport-Security`

## 7. API exposure

- OpenAPI is publicly available.
- This exposes the full API surface to anyone who can reach the service.

## 8. Secrets and configuration

- Default secret key is validated for production.
- CORS origin validation exists for production.
- Real platform credentials are not configured in this environment.

## 9. CSRF and sessions

- No CSRF token was observed.
- Authentication uses bearer tokens.
- Cookie use is limited; `SameSite=lax` applies where cookies are used.

## 10. Performance risk

- Dashboard health took 8.19 s in the tested environment.
- Slow health checks can hide failures and affect monitoring.

## 11. Recommendations

1. Enforce rate limiting on authentication and API routes.
2. Add security headers in middleware or the reverse proxy.
3. Restrict or protect OpenAPI in production.
4. Reduce dashboard health time.
5. Add a login and logout flow if browser access is required.
6. Keep production secrets out of source control.
7. Review CORS settings before public deployment.
8. Run a dependency and secret scan before release.
