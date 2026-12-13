# PHASE 16 — KNOWN LIMITATIONS

1. No background worker process; tasks run synchronously in API process.
2. No S3-compatible object storage abstraction; local filesystem only.
3. No Prometheus metrics or alerting.
4. Media processing not isolated.
5. Frontend lint baseline: 460 errors (mostly `any`).
6. Playwright E2E not run in this environment.
7. Restore test not performed.
8. Legal review not performed.
9. SBOM not generated.
10. Real platform publishing not tested (no credentials).
11. Real video generation depends on local FFmpeg and provider access.
12. Redis optional; not used as queue.
13. No account lockout or CSRF tokens.
14. Dependency CVE scan not run locally.
