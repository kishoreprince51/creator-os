# Certificate and Trust Management

## Development
`ensure_test_signer` generates a local CA and a leaf certificate with OpenSSL in
`backend/var/signing/`. The directory is gitignored. The signer is labelled
`DEVELOPMENT` and reports trust `UNTRUSTED`.

## Production
Not configured. There is no production certificate, trust list, timestamp authority
or revocation service. Production signing requires Boss approval and a real
certificate chain. The code refuses to claim trusted signing when these are absent.

## Limits
No OCSP or CRL check runs. Revocation is reported `NOT_CHECKED`, never
`NOT_REVOKED_AT_CHECK_TIME`.
