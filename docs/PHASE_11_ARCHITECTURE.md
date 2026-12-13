# Phase 11 Architecture

```
Phase 10 render output
  -> asset hash record (streaming SHA-256)
  -> Content Passport version snapshot
  -> C2PA manifest builder
  -> development or production signer
  -> C2PA embed (sign_file)
  -> independent reopen and validation
  -> verification run with split statuses
  -> provenance event chain
  -> JSON / report export
```

## Layers
- `models/provenance.py`: storage.
- `services/provenance.py`: hashing, signing, verification, lineage, events.
- `routers/provenance.py`: API.
- `frontend/(app)/authenticity`: UI.

## Status model
File hash, manifest presence, manifest form, signature, asset binding, signer trust,
revocation, ingredients and overall result are separate fields. Factual truth is never
reported by this system.
