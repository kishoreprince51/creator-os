# Phase 13 — Frontend Transformation

## Reference

- Reference app: Postiz (`reference/postiz-app/`, AGPL-3.0, git-ignored).
- The reference stack (Docker + Postgres + Redis) was not started on this machine.
  The shipped screenshots in `reference/postiz-app/.github/assets/screen-002.png` to
  `screen-004.png` and the source were inspected for layout and component ideas:
  dark sidebar with workspace header and contextual sub-navigation, calendar grid,
  stat cards, split detail panels.
- No Postiz code was copied. Only layout and UX ideas were reused inside the
  existing CreatorOS design tokens and components.

## Navigation

The sidebar now has five primary destinations:

1. Overview (`/dashboard`)
2. Workflows (`/workflows`)
3. AI Workforce (`/agents`)
4. Content Studio (`/studio`)
5. Control Centre (`/control`)

Secondary features live in contextual sub-navigation and in Settings:

- Workflows: Runs, Task board, Manager console.
- AI Workforce: Workforce, Task board.
- Content Studio: Workspace, Projects, Media and assets, Creative briefs, Scripts, Editor, Production, Assembly.
- Control Centre: Social Accounts, Publishing calendar, Approvals, Publishing jobs, Governance, Compliance, Safety, Analytics, Audit log, Settings.
- Settings has a Modules grid with every remaining page.

## Pages

| Page | Path | What it shows |
| --- | --- | --- |
| Overview | `/dashboard` | Boss command input, Run full workflow, stats, current production pipeline, Manager status, pending approvals, active agents, real media previews, notifications, health, recent content, publishing status. |
| Workflows | `/workflows` | Visual connected stage pipeline, run list, stage detail output, task event timeline, Resume and Cancel controls. All data comes from the backend. |
| AI Workforce | `/agents` | Manager card, grouped team cards, role and skills, live status, detail drawer with activity from `/agents/{id}/activity` (tasks, events, runs, outputs, errors). |
| Content Studio | `/studio` | Tabs: Overview, Scripts, Assets, Edit and render, Publish prep. Real briefs, scripts, media previews, editor timelines, render jobs and readiness checks. |
| Control Centre | `/control` | Hub cards with live counts to every control page, pending approvals and recent audit events. |
| Social Accounts | `/control/accounts` | YouTube and Instagram connection cards with required server settings, redirect URI, scopes, app review notes, Connect buttons, account list, health check and Disconnect. |
| Publishing calendar | `/control/calendar` | Month grid with platform, account and kind filters, day agenda and connected accounts. Events come only from stored schedules and jobs. |
| Governance | `/control/governance` | Moderation, safety, compliance and audit summary. |
| Task board | `/tasks` | Task table, filters, create task, detail drawer with events, Cancel and Retry. |
| Approvals | `/approvals` | Filter tabs, cards, detail drawer, Approve and Reject. |
| Publishing jobs | `/publishing` | Campaigns, jobs, schedule, verified publications, platform capability, new campaign form. |
| Projects | `/projects` | Project cards and create form. |
| Settings | `/settings` | Theme choice, workspace info, modules grid, system settings editor. |
| Notifications | `/notifications` | Unread and all filters, mark read, mark all read. |

## Backend additions (minimal)

- `POST /workflows/{id}/cancel`: cancels a workflow and its open stages.
- `GET /agents/{id}/activity`: tasks, events, runs, outputs and errors for one agent.
- `GET /media/{id}/content`: streams a stored file for preview (token in header, cookie or query).
- Workflow stages now assign a real `agent_id`, update the agent `current_task_id` and
  `last_execution_at`, write `AgentRun` rows on terminal states, and stop when a run is `CANCELLED`.
- `GET /publishing/calendar` now returns `kind` (scheduled, published, failed, draft),
  title from the metadata snapshot, account name, URL and error, and accepts platform and account filters.
- `GET /publishing/accounts/callback` no longer requires a session. It validates the OAuth
  session by signed `state` and platform.
- Fixed `list_workflows` ordering to use `WorkflowRun.started_at` (the model has no `created_at`).

## Verification

- `npx tsc --noEmit`: passed.
- `NEXT_OUTPUT_EXPORT=1 npx next build`: passed, all routes exported including `/control/accounts`, `/control/calendar`, `/control/governance`.
- Backend `pytest tests/test_workflow.py -q`: 6 passed.
- Playwright `e2e/visual.spec.ts` on desktop (1440x900) and mobile (Pixel 7): 37 passed, 1 skipped (a mobile-only test on the desktop project).
  The spec checks: every page loads, has its heading, no page errors, no horizontal overflow,
  primary navigation, Content Studio tabs, Social Accounts requirements, calendar month navigation,
  and the mobile sidebar.
- Screenshots: `docs/screenshots/desktop/*.png` and `docs/screenshots/mobile/*.png` (14 pages each).

## Retired platforms

TikTok support was removed from the app. TikTok is not offered for publishing,
accounts, calendar filters, releases, analytics, moderation policies, compliance
policies or export profiles. The backend rejects `tiktok` as an unsupported platform,
and startup cleanup removes old TikTok seed rows.

## Known limits

- Instagram and YouTube OAuth need real client credentials in the server environment
  (`YOUTUBE_CLIENT_ID/SECRET`, `INSTAGRAM_CLIENT_ID/SECRET`) and a
  public redirect URI. The UI shows these requirements honestly and does not fake a connection.
- No image or video generation provider is configured, and no real upload adapter is enabled.
  The workflow still stops at the visuals stage and publishing gates fail closed.
- The Postiz reference app itself was not run (Docker stack not started); only its shipped screenshots and source were reviewed.
