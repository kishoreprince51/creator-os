# Test Execution Report

Date: 2026-12-16

## 1. Environment

- Backend: FastAPI on Python virtualenv.
- Database for tests: isolated QA copy `C:/Users/maste/AppData/Local/Temp/creatoros-audit/qa.db`.
- Real database `backend/creatoros.db` was not changed by tests.
- Frontend: Next.js 16.
- Ollama: available at `http://127.0.0.1:11434`.
- Whisper tiny model: cached.
- FFmpeg: available.

## 2. Backend tests

### 2.1 Full suite before fixes

Command:
`cd backend && PYTHONPATH=. python -m pytest -q`

Result: 50 passed, 2 failed, 643.62 s.

Failures:
- `tests/test_creator.py::test_creator_project_flow`
  - `ValueError: could not convert string to float: '3s'`
  - `AttributeError: 'list' object has no attribute 'get'`
- `tests/test_media.py::test_media_upload_and_process`
  - `assert 404 == 200` on transcript export after Whisper failed with `Library cublas64_12.dll is not found or cannot be loaded`

### 2.2 Targeted regression suite after fixes

Command:
`cd backend && PYTHONPATH=. python -m pytest tests/test_creator.py tests/test_media.py tests/test_workflow.py -q`

Result: 13 passed, 0 failed, 366.98 s.

New regression tests:
- `test_storyboard_duration_parsing`
- `test_model_list_answers_are_normalised`
- `test_publish_stage_does_not_reuse_another_workflow_approval`

### 2.3 Media pipeline debug

Command: temporary debug script using a 3 second test video.

Result:
- Upload: 200
- Process: 200
- Operations: metadata, audio extraction, transcription, frame extraction, scene detection all `COMPLETED`
- Transcript export: 200
- Asset status: `COMPLETED`

## 3. Frontend checks

- `npx tsc --noEmit`: exit 0.
- `npx eslint src`: 590 problems (575 errors, 15 warnings).
- `npm run build` with `NEXT_OUTPUT_EXPORT=1`: exit 0, 36 routes generated.

## 4. Browser checks

Script: `frontend/qa-audit.cjs`

- Routes tested: 31, desktop and mobile.
- Page errors: 0.
- Failed API responses: 0.
- Horizontal overflow: 0.
- Overlay runtime errors: 0.
- Thin legacy pages remain: `/manager`, `/media`, `/scripts`, `/editor`, `/production`, `/budget`, `/integrations`.

Script: `frontend/qa-flows.cjs`

- Projects create and persist after reload: pass.
- Empty project submit disabled: pass.
- Workflow created, appears on dashboard, blocked state shown, listed: pass.
- Agent drawer: pass.
- Task create, persist, drawer: pass.
- Notifications mark all read: 6 to 0: pass.
- Theme toggle persists: pass.
- Accounts page shows honest not configured notice, no TikTok: pass.
- Calendar month navigation: pass.
- Mobile sidebar navigation: pass.
- Page errors: 0.
- Bad API responses: 0.
- Console errors: 2 expected initial 401 responses from `/auth/me`.

## 5. Playwright visual tests

Command:
`npx playwright test e2e/visual.spec.ts --reporter=line`

Result: 37 passed, 1 skipped, 4.9 minutes.

## 6. Security probe

Command: `security_probe.py` against QA backend.

Result: 17 of 23 checks passed.

Passed:
- Unauthenticated access rejected for projects, dashboard, workflows, accounts.
- Invalid token rejected.
- Wrong password rejected.
- Setup disabled after first admin.
- Boss login.
- Viewer login.
- Viewer cannot create projects, workflows, or connect accounts.
- Viewer can read projects.
- Unknown workspace returns 404.
- Bad upload extension rejected.
- MIME mismatch rejected.
- Media content path traversal rejected.
- Logout.
- OpenAPI available.

Failed:
- Upload role checks return 403 because viewer has no workspace; this is expected for a non-boss user without workspace access.
- Rate limiting not enforced.
- No security headers.
- Dashboard health took 8.19 s.

## 7. Performance observations

- Dashboard health: 8.19 s in the tested environment.
- Security probe rate limit loop: 130 requests in 3.31 s.
- Backend full suite: 643.62 s.
- Playwright visual suite: 4.9 minutes.

## 8. Accessibility observations

- No automated accessibility scanner was run.
- Manual crawl found no horizontal overflow on mobile routes.
- UI text and status chips are present on main pages.
- Further accessibility review is needed for keyboard-only and screen reader use.

## 9. Known blocked items

- Real YouTube and Instagram OAuth and publishing: missing credentials.
- Video, image, music, sound effect, and OCR providers: not configured.
- Production C2PA signer: missing certificate.
- No login or logout UI is exposed; access uses loopback auto-login.
