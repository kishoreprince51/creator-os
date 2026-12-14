# Authentication and First-Run Setup (CreatorOS AI)

## Overview
- Default Boss credentials are no longer shipped in client code.
- On first run, the setup wizard creates the initial administrator.

## Endpoints
- `GET /api/v1/auth/setup/status` returns `{"needs_setup": true|false}`.
- `POST /api/v1/auth/setup` creates the first Boss (only when no Boss exists).
- `POST /api/v1/auth/login` authenticates a user.
- `POST /api/v1/auth/logout` clears the session.
- `GET /api/v1/auth/me` returns the current user.

## Rules
- Setup is disabled once any Boss account exists.
- Password must be at least 8 characters.
- Existing Boss accounts are preserved; bootstrap does not reset passwords.

## Cookies
- `access_token` is httpOnly.
- `secure` flag follows `IS_PRODUCTION`.
- `samesite=lax`.

## Client behavior
- Login page has no pre-filled credentials.
- If setup is needed, the client redirects to `/setup`.
- Unauthenticated users are redirected to `/login`.
