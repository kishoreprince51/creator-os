# Phase 15 Platform Metric Matrix

Availability statuses: `AVAILABLE`, `AVAILABLE_WITH_RESTRICTIONS`, `REQUIRES_PERMISSION`, `REQUIRES_APP_REVIEW`, `MANUAL_IMPORT_ONLY`, `NOT_SUPPORTED`, `UNKNOWN`.

## Adapters

- YouTube Analytics API v2: `NOT_CONFIGURED` (no credentials configured).
- Instagram Graph API insights: `NOT_CONFIGURED`.
- TikTok Display API: `NOT_CONFIGURED`.
- Manual import: `AVAILABLE`.

## Matrix

| Metric | YouTube | Instagram | TikTok |
|---|---|---|---|
| views | AVAILABLE | AVAILABLE | AVAILABLE |
| impressions | REQUIRES_PERMISSION | NOT_SUPPORTED | NOT_SUPPORTED |
| reach | NOT_SUPPORTED | AVAILABLE | AVAILABLE_WITH_RESTRICTIONS |
| likes | AVAILABLE | AVAILABLE | AVAILABLE |
| comments | AVAILABLE | AVAILABLE | AVAILABLE |
| shares | AVAILABLE | AVAILABLE | AVAILABLE |
| saves | NOT_SUPPORTED | AVAILABLE | REQUIRES_APP_REVIEW |
| watch_time_seconds | AVAILABLE | AVAILABLE_WITH_RESTRICTIONS | REQUIRES_APP_REVIEW |
| avg_view_duration_seconds | AVAILABLE | AVAILABLE_WITH_RESTRICTIONS | REQUIRES_APP_REVIEW |
| followers_gained | AVAILABLE | AVAILABLE_WITH_RESTRICTIONS | NOT_SUPPORTED |
| ctr | REQUIRES_PERMISSION | NOT_SUPPORTED | NOT_SUPPORTED |

A missing metric means it was not measured. It is never shown as zero.
