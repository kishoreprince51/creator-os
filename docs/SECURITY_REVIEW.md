# Security Review — Autonomous Platform Branch

Scope: the new workflow engine, the new endpoints, the redesigned shell and the
publishing calendar. Existing modules were reviewed only where this branch touches them.

## Controls that are in place

| Area | Control | Where |
|---|---|---|
| Authentication | JWT, HTTP-only cookie, bearer token for the desktop shell | `deps.py`, `routers/auth.py` |
| Desktop sign-in | Loopback-only `POST /auth/local`, boss account only, audit event | `routers/auth.py` |
| Production guard | Startup fails if `ALLOW_LOCAL_AUTO_LOGIN` is true in production | `config.py` |
| Authorization | `require_boss` on workflow create, resume, approvals, publishing | `routers/workflows.py` |
| Tenant isolation | Every query filters `workspace_id` | `services/workflow.py` |
| OAuth | Random `state`, 10-minute expiry, single use | `services/publishing.py` |
| Token storage | Fernet encryption keyed from `SECRET_KEY` | `services/publishing.py` |
| Publishing | Adapters fail closed when credentials are absent; no simulated upload | `services/publishing.py` |
| Publishing gate | Release authorization plus moderation gate before upload | `services/release.py` |
| Moderation | Hard blocks for CSAM and dangerous instructions cannot be approved | `services/moderation.py` |
| Audit | Workflow create, stage transitions, approvals, publishing | `services/audit.py` |
| Input bounds | Instruction limited to 3–4000 characters | `routers/workflows.py` |
| Command injection | TTS text is written to a file, never interpolated into PowerShell | `services/voiceover_service.py` |

## Findings and status

### 1. Local auto-login gives a boss token to any local process — accepted, documented

The endpoint accepts only loopback clients and only when `ALLOW_LOCAL_AUTO_LOGIN` is true.
On a shared computer, another local user process could call it while the backend runs.
Mitigation: set `ALLOW_LOCAL_AUTO_LOGIN=false` and use the setup account on shared machines.
Production refuses to start with the flag on.

### 2. Desktop token is stored in local storage — accepted for now

The Tauri shell is a static export with no third-party scripts, so the XSS surface is small.
A future change should move the token to the Tauri secure store or keep it in memory only.

### 3. Workflow stages run in a background thread — bounded

A stage can run for minutes (LLM, TTS, transcription). The thread uses its own database
session and records every failure. There is no unbounded queue: one thread per workflow.
A production deployment should move stage execution to the existing Celery worker.

### 4. LLM output is untrusted text — handled

Model output is stored as data and shown as text. It is never executed. JSON parsing is
bounded and a parse failure becomes a real stage failure, not a fake success.

### 5. Media path handling — reviewed

Workflow output paths use the workflow UUID under the media root. No user string is used
as a path segment. Publishing resolves the stored storage reference and verifies a SHA-256
checksum before upload.

### 6. Calendar endpoint — read-only

`GET /publishing/calendar` returns schedules for the caller's workspace only. It writes
nothing and exposes no tokens.

## Not configured, therefore blocked

- Visual and audio moderation models: transcript and metadata checks run; visual and audio
  checks report `NOT_CONFIGURED`.
- Malware scanning of uploads: not configured.
- C2PA production signing: no certificate.
- Instagram and YouTube upload: no owner OAuth credentials.

These are reported as blockers in the interface. They are never shown as success.
