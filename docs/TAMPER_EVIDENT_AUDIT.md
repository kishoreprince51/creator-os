# Tamper-Evident Audit

`provenance_events` is append-only by convention. Each row stores the previous
event hash, a canonical JSON payload, the actor and a SHA-256 event hash.

`GET /provenance/assets/{id}/verify-chain` recomputes the link sequence. It detects
a broken chain, but it cannot stop a database owner from rewriting all rows. No
blockchain is used.
