# Secure Key Management

- No private key is committed.
- The development key is generated at runtime and ignored by Git.
- The key is read only inside the signing service.
- The key is never returned by an API or written to logs.
- `POST /signers/{id}/disable` stops a signer.
- Production key providers (KMS, HSM, remote signing) are not configured.

A production deployment must move the key to a hardware-backed or managed service
and add access control, rotation and expiry monitoring.
