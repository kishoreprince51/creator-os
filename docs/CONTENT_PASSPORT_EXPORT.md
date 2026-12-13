# Content Passport Export

`GET /passports/{id}/export` returns JSON with passport ID, asset ID, project ID,
manifest, checksum, status and schema `creatoros.passport.v1`.

A human-readable PDF report, redacted export and C2PA manifest sidecar export are
not implemented yet. The JSON export is not a C2PA manifest.
