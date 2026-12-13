# Phase 15 Database Schema

Migration: `6b4bb227215d_phase15_analytics_schema.py`

## New tables

- `analytics_collection_jobs`
- `analytics_metric_observations`
- `content_performance_features`
- `performance_baselines`
- `content_experiments`
- `experiment_variants`
- `experiment_observations`
- `experiment_results`
- `performance_recommendations`
- `analytics_learning_records`
- `analytics_forecast_runs`
- `analytics_forecast_predictions`
- `analytics_reports`
- `analytics_alerts`
- `analytics_audit_events`

## Links

Analytics observations link to `workspaces` and `publishing_jobs`. Experiments link to workspace and optional project. Recommendations link to workspace. Learning records link to recommendations.
