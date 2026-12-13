# Phase 14 Known Limitations

- No real platform credentials or authorized accounts exist. No real upload was run.
- YouTube, Instagram and TikTok adapters fail closed with `NOT_CONFIGURED`.
- OAuth callback implementation is untested against a real provider.
- PKCE, refresh rotation and provider revocation are not implemented.
- Upload progress is not reported because no provider reports it here.
- Resumable and chunked upload sessions are modeled but not executed.
- No worker process. Submit runs synchronously in the request.
- Scheduler must be called by an external worker.
- Mocked tests only. They are not proof of platform integration.
- No PDF campaign report.
- No webhook receiver.
- Rate-limit backoff and jitter are not implemented.
- Manager Agent does not create publishing tasks yet.
- Full backend suite was not rerun.
