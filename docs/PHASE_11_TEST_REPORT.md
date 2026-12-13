# Phase 11 Test Report

## Executed
- `backend/tests/test_provenance.py` with real FFmpeg and real C2PA signing.
- Result: 1 passed.

The test:
1. Creates a real H.264 MP4 with FFmpeg.
2. Creates a Phase 6 passport through the existing API.
3. Calculates a streaming SHA-256 and checks `HASH_VERIFIED`.
4. Creates passport version 1.
5. Reads live C2PA capabilities and asserts SDK availability.
6. Signs and embeds a manifest with the development signer.
7. Asserts signature and binding valid, trust `UNTRUSTED`.
8. Asserts the signed checksum differs from the pre-signing checksum.
9. Reopens and verifies the embedded manifest.
10. Flips one byte and asserts verification becomes invalid.
11. Asserts hash mismatch.
12. Verifies the audit chain.

## Full backend suite
First run: 28 passed, 1 failed. `test_creator_project_flow` failed because Phase 4 and
Phase 8 both define `CreativeBrief`. I changed the Phase 4 service and router to import
the Phase 4 model explicitly. The failing test then passed on its own (1 passed,
918 s). The full suite was not run again after that one-line import fix.

## Not executed
- MOV, JPEG, PNG, WAV, MP3 and WebP operations.
- Expired, revoked or externally trusted certificates.
- OCSP/CRL and timestamp authority.
- Multi-ingredient manifests.
- Public verification page.
- PDF export.
