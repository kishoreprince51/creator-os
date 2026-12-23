# Missing Features Report

Date: 2026-12-16

## Not implemented

- Temporal or equivalent durable workflow engine.
- Promptfoo integration.
- DeepEval integration.
- whisperX live integration.
- PySceneDetect live integration.
- RSS, GDELT, and Google Trends connectors.
- Closed-loop researcher and manager feedback automation.
- Music authorization workflow.
- CSRF protection.
- Webhook signature verification.
- Enforced API rate limiting.

## Partially implemented

- Langfuse and OpenTelemetry: optional service only, no installed SDK or dashboard.
- Wikimedia Commons: adapter exists but live call is blocked.
- R2/S3 storage: adapter exists but not configured or tested live.
- YouTube and Instagram publishing: OAuth scaffolding only, fail-closed adapters.
- Analytics: ingestion and recommendations exist, platform credentials missing.
- Trend intelligence: GitHub, Hugging Face, arXiv, and Stack Exchange connectors exist.
- Boss dashboard: many pages exist, but AI evaluation and some usage pages are not data-backed.

## Blocked by external requirements

- YouTube OAuth app and credentials.
- Instagram OAuth app and credentials.
- Production C2PA certificate.
- Langfuse credentials.
- OCR, video, image, music, and sound effect providers.

## Notes

- TikTok was removed from the application.
- No test content was published.
- No mock success was treated as live evidence.
