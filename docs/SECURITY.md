# Security (Phase 2 additions)

- SSRF: allowlisted connector URLs; repository identifiers validated.
- Prompt injection: retrieved content treated as data, not instructions.
- Credentials stored server-side via env; never sent to model.
- Workspace isolation enforced on all endpoints.
