# Phase 15 Analytics API Research

## YouTube Analytics API

- Scope: `yt-analytics.readonly`.
- Data latency is commonly 48-72 hours.
- Available metrics include views, watch time, average view duration, likes, comments, shares, subscribers gained and lost, and traffic sources where authorized.
- Impressions and CTR may require additional permissions and are not assumed for all channels.

## Instagram Graph API

- Professional account required.
- Permissions include `instagram_basic` and `instagram_content_publish`.
- Media insights include reach, views or plays where available, likes, comments, shares and saves.
- Watch-time and follower metrics are available only with restrictions.
- Data can be delayed up to 48 hours.

## TikTok Display API

- Requires `video.list`.
- Available metrics include views, likes, comments and shares.
- Historical reporting and audience metrics require additional scopes or TikTok API for Business access.
- Content Posting API does not grant all analytics data automatically.

## Implementation status

No real credentials are configured. All official adapters return `NOT_CONFIGURED`. Manual import is implemented for authorized values.
