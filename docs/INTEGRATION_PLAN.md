# Integration Plan

## Principle

One application, one database, one auth system. External repositories supply patterns,
not code. Every stage runs a real service and records a real result.

## Delivered in this branch

### Foundation

- Branch `integration/autonomous-platform`.
- `reference/` clones, git-ignored.
- Six evaluation documents plus `SKILL_USAGE_MATRIX.md`.
- No new runtime dependency.

### Orchestration

- `workflow_runs` and `workflow_stages` tables.
- `services/workflow.py`: parse command, create project, create stage tasks, run stages,
  block with a reason, resume.
- `routers/workflows.py`: list, create, get, resume, capabilities.
- Stage order: research → brief → script → voice → visuals → edit → subtitles → QC →
  compliance → approval → publish.
- Approval stage creates a real `Approval` row. Publishing waits for it.

### Interface

- Five destinations: Overview, Workflows, AI Workforce, Content Studio, Control Centre.
- All existing modules remain under grouped navigation.
- Dark and light themes, responsive layout, keyboard focus, reduced-motion safe transitions.
- Overview: greeting, health, command composer, active workflow, approvals, agent activity,
  recent content, publishing status.
- Workflows: list, live stage detail, stage output, blockers, resume.
- AI Workforce: registry-driven cards, current task, workflow link, history.
- Content Studio: creative projects, projects, media upload.
- Control Centre: accounts, calendar, approvals, governance.

### Publishing

- `GET /publishing/calendar` month view from stored schedules.
- Account connect, disconnect and health reuse the existing service.

## Remaining work, in order

1. **Image and video provider.** Add one provider adapter (local or free tier) so the
   visuals stage can succeed. Until then the pipeline blocks at visuals, by design.
2. **Timeline render.** Connect the edit stage to the existing editor/assembly render job
   so a real MP4 is produced from voice, visuals and subtitles.
3. **Instagram and YouTube upload adapters.** Implement resumable upload against the
   official APIs. Needs owner credentials:
   - `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`
   - `INSTAGRAM_CLIENT_ID`, `INSTAGRAM_CLIENT_SECRET`
   - A public HTTPS redirect URI registered in each developer console.
4. **Celery execution.** Move stage execution from the request thread to the worker.
5. **Cloud deployment.** Frontend, backend, PostgreSQL, Redis, worker and media storage.
   No paid resource without owner approval.
6. **End-to-end publishing test** with a private test video and a test channel.

## Credential and approval steps that only the owner can do

| Step | Owner action |
|---|---|
| Google OAuth | Create a Google Cloud project, enable YouTube Data API v3, set the consent screen, add the redirect URI |
| Meta OAuth | Create a Meta app, add Instagram Graph permissions, complete App Review for accounts you do not manage |
| Production signing | Provide a C2PA certificate and key reference |
| Cloud hosting | Approve a host and a budget (target ₹0) |

## Verification in this branch

- `pytest tests/test_workflow.py` — 6 passed (orchestration, blocking, resume, capabilities).
- `NEXT_OUTPUT_EXPORT=1 next build` — 33 static routes, no type errors.
- Live backend run: research stage completed, brief stage recorded a real model timeout,
  then the model fallback was added and measured.
