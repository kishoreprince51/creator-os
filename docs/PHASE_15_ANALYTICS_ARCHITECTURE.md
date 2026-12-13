# Phase 15 Analytics Architecture

CreatorOS Phase 15 adds analytics intelligence on top of Phase 14 publishing records. It does not rebuild publishing or agent orchestration.

## Components

- Analytics router: `backend/app/routers/analytics.py`
- Analytics service: `backend/app/services/analytics.py`
- Analytics models: `backend/app/models/analytics.py`
- Frontend page: `frontend/src/app/(app)/analytics/page.tsx`
- Metric availability registry is returned by `/api/v1/analytics/sources/capabilities`.

## Data flow

1. Phase 14 `PublishingJob` records with state `PUBLISHED` are the source of truth for published content.
2. `POST /api/v1/analytics/collect` creates collection jobs. With no credentials, each job is marked `NOT_CONFIGURED`.
3. `POST /api/v1/analytics/import` records authorized manual values as `MANUAL_IMPORT` observations.
4. `AnalyticsMetricObservation` stores raw and normalized provenance.
5. Overview, platform, video, insight, recommendation, experiment, forecast, report and alert features read stored observations only.
6. No platform metric is invented or shown as zero when missing.

## Agent boundary

The Analytics Agent cannot publish, modify or delete content. It only collects, validates, normalizes and reports authorized data.
