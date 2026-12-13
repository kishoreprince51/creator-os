# Phase 11 Security Threat Model

See `PHASE_11_THREAT_MODEL.md` for the control table. Key points:

- Signing requires the Boss role.
- Development keys are gitignored and never returned.
- All embedded manifest data is treated as data.
- File paths stay under the media root.
- Hash mismatch creates an audit event.
- No remote manifest URL is fetched.
- No production trust anchor is configured.
