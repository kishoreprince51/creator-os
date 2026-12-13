# Phase 15 Data Pipeline

## Collection

- Source: Phase 14 `PublishingJob` records with state `PUBLISHED`.
- Collection jobs are stored in `analytics_collection_jobs`.
- Official adapters are not configured and return `NOT_CONFIGURED`.
- Manual imports create `COMPLETED` collection jobs.

## Validation

- Unknown metrics are rejected.
- Negative values are rejected, except follower gain where signed values may be meaningful.
- Missing metrics are not converted to zero.
- Duplicate and stale measurements retain their original reporting context.

## Normalization

- Metric definitions are stored with each observation.
- Platform, unit, measurement period, source, API version, data quality and freshness are stored.
- Historical snapshots are preserved.

## Audit

Every collection, import, recommendation decision, experiment and alert action is recorded in `analytics_audit_events`.
