# Destination Readiness

Each destination is evaluated in a separate clearance run. Results are never shared.

For a destination to be upload-ready:
1. Platform policy source is `VERIFIED`.
2. An active platform policy version exists.
3. The account exists for the workspace.
4. Account authorization is `AUTHORIZED`.
5. API access is `AVAILABLE`.
6. Content checks pass.
7. Boss approval exists.

The system does not call YouTube, Instagram or TikTok. No OAuth app is configured.
No account is seeded as authorized. A test record is required before a destination
can pass. Access tokens are not stored in this phase.
