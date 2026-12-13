# C2PA Integration

- SDK: `c2pa-python` 0.39.1, backed by the official `c2pa-rs` native library.
- C2PA specification reported by the SDK: 2.4.0.
- Adapter: `backend/app/services/provenance.py`.
- Manifest: claim generator `CreatorOS/1.0`, one `c2pa.actions` assertion with
  `c2pa.created` and IPTC digital source type `trainedAlgorithmicMedia`.
- Signing algorithm: PS256.

The adapter signs to a new file, reopens it with `c2pa.Reader`, and parses
`get_validation_results()`. It does not report success from the signing call alone.

The SDK rejects self-signed certificates, so the test signer uses a local CA and a
leaf certificate.
