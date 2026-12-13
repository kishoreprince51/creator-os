# Content Passport Architecture

Phase 11 extends `content_passports` with immutable version snapshots in
`content_passport_versions`. A snapshot stores the passport manifest, asset ID,
project ID, timeline version and a SHA-256 checksum over canonical JSON.

Identity and final file facts come from the Phase 6 passport and Phase 10 render
record. Generation metadata comes from `production_assets`. Rights references keep
pointing at Phase 6 tables; they are not copied into the passport.

The passport records verification results separately: hash, manifest, signature,
binding, signer trust, revocation and ingredients.
