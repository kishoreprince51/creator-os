# C2PA Signing and Verification

## Signing
1. Check asset exists.
2. Create signing operation.
3. Build manifest.
4. Sign and embed with `Builder.sign_file`.
5. Reopen output.
6. Collect validation results.
7. Store final SHA-256 and manifest record.
8. Mark signed only if embedding succeeded.

## Verification
Intermediate `signingCredential.untrusted` is recorded as an untrusted signer, not
as a signature failure. Hash mismatch failures set binding to `MISMATCH` and overall
to `INVALID`. Network revocation checks are not configured and report `NOT_CHECKED`.

The internal SHA-256 is compared with the stored value. It is not compared with the
C2PA hard binding value.
