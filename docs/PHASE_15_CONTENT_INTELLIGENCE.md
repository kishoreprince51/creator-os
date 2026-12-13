# Phase 15 Content Intelligence

Content intelligence uses stored performance observations only.

## Current behavior

- `/api/v1/analytics/insights` returns platform view patterns.
- Recommendations are generated only when at least three measured publications exist for a platform.
- A recommendation is `PROPOSED` until Boss approval.
- Approved recommendations create `AnalyticsLearningRecord` entries.

## Correlation boundary

Insights are correlations, not causation. Small samples are labeled `INSUFFICIENT_DATA`. No insight becomes permanent strategy without Boss approval.
