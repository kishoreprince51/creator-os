# Provider License Register

Date: 2026-12-16

| Provider | Source | License / terms | Notes |
|---|---|---|---|
| Langfuse core | https://github.com/langfuse/langfuse | MIT, with enterprise code in `ee` | Optional self-hosted tracing |
| Langfuse Python SDK | https://github.com/langfuse/langfuse-python | MIT | Python 3.11+ |
| OpenTelemetry | https://opentelemetry.io/ | Apache 2.0 | Vendor-neutral tracing |
| Temporal | https://github.com/temporalio/temporal | MIT | Not integrated; existing queue retained |
| Openverse API | https://api.openverse.org/v1/ | API terms and per-work licenses | License metadata must be checked |
| Wikimedia Commons API | https://commons.wikimedia.org/wiki/Commons:API | Varies by file | Attribution and multi-license caveats |
| whisperX | https://github.com/m-bain/whisperX | BSD-2-Clause | Optional dependency |
| PySceneDetect | https://github.com/Breakthrough/PySceneDetect | BSD-3-Clause | Optional dependency |
| Cloudflare R2 | https://developers.cloudflare.com/r2/ | Service terms | S3-compatible storage |
| promptfoo | https://github.com/promptfoo/promptfoo | MIT | Local evaluation |
| DeepEval | https://github.com/confident-ai/deepeval | Apache 2.0 | Optional evaluation |

## Rules

- Check transitive dependency licenses before adoption.
- Do not add AGPL or restricted-license code without approval.
- Record model licenses separately from code licenses.
- Treat API terms as binding even when the code is open source.
