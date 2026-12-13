# Phase 14 API Documentation

Base: `/api/v1/publishing`.

Accounts: `GET /platforms`, `GET /platforms/capabilities`, `GET /accounts`,
`POST /accounts/connect`, `GET /accounts/callback`,
`POST /accounts/{id}/reconnect`, `POST /accounts/{id}/disconnect`,
`GET /accounts/{id}/health`.

Campaigns: `POST /campaigns`, `GET /campaigns`, `GET /campaigns/{id}`,
`POST /campaigns/{id}/validate`, `POST /campaigns/{id}/approve`,
`POST /campaigns/{id}/submit`.

Jobs: `GET /jobs`, `GET /jobs/{id}`, `POST /jobs/{id}/retry`,
`POST /jobs/{id}/cancel`, `POST /jobs/{id}/reconcile`,
`POST /jobs/{id}/verify`, `GET /jobs/{id}/status`.

Schedules: `GET /schedules`, `POST /scheduler/run`.

Publications: `GET /publications`, `GET /dashboard`.

No endpoint returns a token. Boss role is required for connect, disconnect, campaign
creation, approval, submit, retry, cancel and scheduler run.
