# Repository Selection

Date: 2026-12-14
Branch: `integration/autonomous-platform`

## Method

1. Cloned each candidate with `git clone --depth 1 --filter=blob:none` into `reference/`.
   `reference/` is git-ignored, so no third-party code enters the CreatorOS tree.
2. Read the license, README, agent guide, package manifests and directory layout.
3. Compared each candidate with the existing CreatorOS modules.
4. Decided: **reuse pattern**, **reuse data format**, or **reject**.

No third-party repository was copied into CreatorOS. All five are AGPL-3.0 or MIT.
See `THIRD_PARTY_LICENSE_AUDIT.md` for the consequence of each license.

## Candidates

### gitroomhq/postiz-app — social publishing

- License: AGPL-3.0.
- Stack: NestJS backend, Next.js frontend, Prisma/PostgreSQL, Redis, provider libraries per platform.
- What it does well: one composer for many platforms, per-account OAuth, a calendar, a
  provider adapter per platform, and a clear separation between scheduling and upload.
- Existing CreatorOS already has: `PlatformAccount`, encrypted credentials, OAuth state
  sessions, campaigns, per-destination jobs, idempotency keys, schedules, verification runs
  and a publishing audit trail (`backend/app/services/publishing.py`).
- Decision: **selected as the UX and adapter-pattern reference. Not merged.**
  - Reuse: composer layout, calendar layout, account card content, per-platform status model.
  - Reject merging its backend: it would add a second user database and a second auth system,
    and AGPL network copyleft would reach the whole CreatorOS service.

### OpenMontageInc/OpenMontage — video production

- License: AGPL-3.0.
- Stack: Python pipeline definitions (YAML), skills per production type, Remotion composer,
  FFmpeg steps, checkpoint and review stages.
- What it does well: explicit, ordered production pipelines with named stages and
  per-stage skills (`pipeline_defs/*.yaml`, `skills/pipelines/*`).
- Decision: **selected as the pipeline-shape reference. Not merged, no code copied.**
  - Reuse: stage order (research → script → voice → visuals → edit → subtitles → QC →
    compliance → approval → publish), per-stage output records, checkpoint/resume idea.
  - Reject as runtime: it is a coding-assistant-driven tool, and the brief says the
    CreatorOS Manager stays the orchestrator. Its AGPL code cannot be copied into a
    non-AGPL product.

### crates/mission-control-dashboard — agent command centre

- License: MIT.
- Stack: Next.js dashboard, agent registry, task board, SSE/WebSocket live updates, RBAC.
- What it does well: agent cards with live status, task assignment view, event stream.
- Decision: **selected as the monitoring-pattern reference.**
  - Reuse: agent card fields (status, current task, last run, capabilities), live polling
    cadence, task table columns.
  - Not embedded: CreatorOS already has its own agent registry and task records. A second
    orchestration service would duplicate them.

### langflow-ai/langflow — visual workflow reference

- License: MIT.
- Stack: Python backend, React Flow canvas, component graph.
- What it does well: a visual graph of nodes and edges with a side panel per node.
- Decision: **reference only, not integrated.**
  - Reason: a full React Flow canvas is a large dependency and a second execution model.
    CreatorOS shows the same information as an ordered stage list with dependencies, which
    is enough for a linear production pipeline.
  - Revisit if the Manager gains branching or parallel fan-out that users must edit by hand.

### getopenpost/openpost — additional scheduling reference

- License: AGPL-3.0.
- Decision: **rejected as a dependency.** Its scheduling model is smaller than the existing
  CreatorOS publishing service. Kept only as a cross-check for calendar fields.

## Result

| Repository | License | Decision | Reused |
|---|---|---|---|
| postiz-app | AGPL-3.0 | Reference | UX patterns, adapter model |
| OpenMontage | AGPL-3.0 | Reference | Pipeline stage order, checkpoint idea |
| mission-control-dashboard | MIT | Reference | Agent monitoring fields |
| langflow | MIT | Reference only | Graph idea, not code |
| openpost | AGPL-3.0 | Rejected | Calendar field cross-check |

The integration branch adds no third-party runtime dependency. The new code is
CreatorOS code that follows the patterns above.
