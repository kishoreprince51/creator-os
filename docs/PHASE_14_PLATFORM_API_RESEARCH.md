# Platform API Research

Checked 2026-12-13.

## YouTube
- Docs: https://developers.google.com/youtube/data/reference/rest/v3/videos/insert
- API: Data API v3 `videos.insert`.
- Scope: `https://www.googleapis.com/auth/youtube.upload`.
- Resumable upload is supported.
- Default upload quota: 100 uploads per day per project.
- Upload status can be polled through `status.uploadStatus`.

## Instagram
- Docs: https://developers.facebook.com/docs/instagram-platform/content-publishing
- Flow: create media container, wait for `FINISHED`, then `media_publish`.
- Account: Instagram professional account.
- Permissions: `instagram_business_basic`, `instagram_business_content_publish`.
- App Review is required for accounts the app does not manage.
- Limit: 50 posts per 24 hours per account.

## TikTok
- Docs: https://developers.tiktok.com/docs/en/content-posting-api-get-started
- Direct Post scope: `video.publish`. Draft upload scope: `video.upload`.
- Endpoint: `POST /v2/post/publish/video/init/`.
- App audit is required for public Direct Post.
- Unaudited apps are limited to private content and a small user count.

## Status in this build
No client credentials or authorized accounts exist here. All three adapters fail
closed with `NOT_CONFIGURED`. No real upload was tested. The capability registry
reports this honestly.
