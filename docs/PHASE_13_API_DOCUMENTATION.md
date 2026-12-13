# Phase 13 API Documentation

Base: `/api/v1/releases`.

- `POST /clearance/evaluate` (Boss)
- `GET /clearance`
- `GET /clearance/{id}`
- `GET /clearance/{id}/destinations`
- `POST /clearance/{id}/approve` (Boss)
- `POST /clearance/{id}/reject` (Boss)
- `POST /clearance/{id}/request-changes` (Boss)
- `POST /clearance/{id}/revoke` (Boss)
- `GET /clearance/{id}/evidence`
- `POST /clearance/{id}/revalidate` (Boss)
- `GET /policies`
- `GET /destinations`
- `GET /authorization`
- `POST /authorization/check`
- `GET /dashboard`
- `GET /audit`

All routes use the existing session auth and workspace header. Evaluate and approval
require the Boss role. Authorization check is server-side and does not trust the UI.
