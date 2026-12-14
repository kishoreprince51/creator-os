# Architecture Comparison

## CreatorOS AI (this repository)

- Modular monolith: FastAPI + SQLAlchemy + SQLite (PostgreSQL in production) + optional Celery.
- One workspace-scoped database. Every record carries `workspace_id`.
- Auth: JWT in an HTTP-only cookie, plus bearer token for the desktop shell.
- Agents are rows in `agents` with capabilities and permissions. Tasks are rows in `tasks`
  with a state machine (`task_state.py`) and a dependency table.
- Publishing is a first-class service: campaigns, destinations, jobs, schedules, verification.
- Governance is first-class: moderation rules, compliance records, approvals, audit log.

New in this branch:

- `workflow_runs` and `workflow_stages` persist one Boss command as an ordered pipeline.
- `services/workflow.py` executes each stage with a real service and records the exact
  blocker when a provider is missing.
- The Manager no longer stops at planning. It plans, runs, blocks, and resumes.

## Postiz

- NestJS backend + Next.js frontend + Prisma + PostgreSQL + Redis.
- Separate provider library per platform; a worker handles scheduled posts.
- Strong: composer and calendar UX, provider abstraction.
- Weak for CreatorOS: a second user table and a second auth system. Merging it would break
  the single-workspace model and add AGPL obligations to the whole service.

## OpenMontage

- Python CLI driven by a coding assistant. YAML pipeline definitions, per-stage skills,
  Remotion composer, FFmpeg.
- Strong: explicit stage order, per-stage artifacts, checkpoints.
- Weak for CreatorOS: the assistant is the orchestrator. CreatorOS needs a server-side
  orchestrator with database state, which is what the new workflow engine provides.

## Mission Control

- Next.js dashboard over an agent registry with SSE/WebSocket and RBAC.
- Strong: live agent cards, task board, event stream.
- Weak for CreatorOS: it is a separate service with its own database. CreatorOS already has
  the registry and tasks; the new AI Workforce page reads them directly.

## Langflow

- Python graph runtime + React Flow canvas.
- Strong: visual node graph.
- Weak for CreatorOS: a second execution model. The production pipeline is linear with
  explicit gates, so an ordered stage list is clearer and cheaper.

## Decision summary

| Concern | Chosen approach |
|---|---|
| Orchestration | CreatorOS Manager + new workflow engine (no external runtime) |
| Social publishing | Existing CreatorOS publishing service, Postiz UX patterns |
| Video pipeline | Existing services, OpenMontage stage order |
| Agent monitoring | Existing registry and tasks, Mission Control card fields |
| Workflow visuals | Ordered stage list with status, not a graph canvas |
| Database | One database, one auth system |
