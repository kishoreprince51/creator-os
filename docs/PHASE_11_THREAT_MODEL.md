# Phase 11 Threat Model

| Threat | Control | Residual risk |
|---|---|---|
| Private key theft | Test key under gitignored `backend/var/signing`; production key provider not configured | Local disk access on this machine |
| Unauthorized signing | `POST /c2pa/assets/{id}/sign` requires Boss role | Stolen Boss session |
| Certificate substitution | Fingerprint recorded per signer | No external trust list |
| Self-signed trust confusion | Trust reported `UNTRUSTED`, never `TRUSTED` for the test CA | User may ignore label |
| Tampered media | C2PA hard binding and SHA-256 verification | Both must be checked |
| Malicious manifest | Reader output treated as data; no code execution | Parser risk in native SDK |
| Path traversal | Storage references joined under media root only | Symlinks not resolved |
| Hash mismatch | Record preserved, event written, verify returns HASH_MISMATCH | Boss notification is event only |
| Audit deletion | Hash chain detects gaps on verification | Database owner can rewrite chain |
| SSRF via manifest URLs | No remote manifest fetch | Not applicable yet |
| Resource exhaustion | Streaming reads; no upload endpoint yet | Large export jobs are synchronous |
| Dependency compromise | Version pinned in requirements | No automated CVE scan |

## Not claimed
A hash chain is not tamper-proof storage. A valid signature is not copyright ownership.
A C2PA manifest is not proof that depicted events are true.
