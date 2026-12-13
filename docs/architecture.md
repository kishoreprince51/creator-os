# CreatorOS AI - Architecture (Phase 1)

## Overview
CreatorOS AI Phase 1 is a modular monolith. It has a FastAPI backend and a Next.js frontend. State is stored in PostgreSQL. Redis is used for worker health and future task queues. Celery is reserved for Phase 2.

## Backend
- FastAPI app in `backend/app/main.py`.
- SQLAlchemy (sync) models in `backend/app/models`.
- Routers in `backend/app/routers`.
- Services in `backend/app/services`.
- Manager Agent logic in `backend/app/agents/manager.py`.

## Frontend
- Next.js App Router in `frontend/src/app`.
- Typed API client in `frontend/src/lib/api.ts`.
- Auth middleware in `frontend/src/middleware.ts`.

## Core concepts
- Workspace: top-level container. Boss owns workspaces.
- Project: content project with status lifecycle.
- Agent: registered agent with status (ACTIVE/INACTIVE/PAUSED).
- Task: unit of work with state machine.
- Approval: Boss decision gate.
- AuditLog: immutable-ish record of actions.

## Authentication
- Cookie-based JWT (`access_token`, httpOnly) plus Bearer header.
- Boss role required for mutating actions.
