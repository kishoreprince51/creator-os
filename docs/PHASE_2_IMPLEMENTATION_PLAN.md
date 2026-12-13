# Phase 2 Implementation Plan

## Scope
Implement Researcher Agent with GitHub discovery, model discovery (Hugging Face), paper discovery (arXiv), community connectors (Reddit/StackExchange/X/Discord status), repository evaluation, evidence storage, reports, dashboard, scheduling, security.

## Steps
1. Extend agent registry: mark researcher ACTIVE (implemented).
2. Data models + Alembic migration for research entities.
3. Connectors: base interface, GitHub, Hugging Face, arXiv, Reddit, StackExchange, X, Discord.
4. Research run orchestration service (pipeline stages).
5. Query generator and source registry.
6. Repository evaluation engine (scoring).
7. License analysis service.
8. Deduplication + update detection.
9. Report generator.
10. Manager integration (research task creation).
11. API endpoints (research runs, github, models, papers, findings, reports, sources).
12. Frontend Research Center pages.
13. Scheduling (basic cron-like via stored schedules + manual trigger).
14. Security controls (SSRF allowlist, token storage, redaction).
15. Tests (unit + integration + E2E).
16. Documentation.

## Constraints
- Use official APIs only.
- No unauthorized scraping.
- No automatic repo execution.
- Honest connector status when credentials missing.
- Workspace isolation enforced.
