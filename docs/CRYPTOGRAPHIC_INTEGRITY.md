# Cryptographic Integrity

`sha256_file` reads 1 MiB chunks, so large files are not loaded into memory.
Each result stores algorithm, digest, size and status.

Statuses: `HASH_PENDING`, `HASHING`, `HASH_VERIFIED`, `HASH_MISMATCH`,
`HASH_FAILED`, `NOT_CHECKED`.

On mismatch the stored record is kept, a `ASSET_HASH_MISMATCH` event is appended,
and the API returns `HASH_MISMATCH`. A matching hash proves byte identity only. It
does not prove ownership or truth.
