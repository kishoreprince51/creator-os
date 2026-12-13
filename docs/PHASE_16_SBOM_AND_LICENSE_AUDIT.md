# PHASE 16 — SBOM AND LICENSE AUDIT

## Status

SBOM generation: NOT performed in this environment. CI can add `pip-audit`, `npm audit`, and SBOM tools.

## Dependencies

- Python: fastapi, sqlalchemy, alembic, pydantic, jose, passlib, redis, celery, psycopg2, httpx, c2pa-python, cryptography, etc. (see requirements.txt).
- Node: next, react, react-dom, playwright, tailwindcss, typescript, eslint.

## License risks

- Model weights and datasets: licenses separate from code; not audited.
- FFmpeg: LGPL/GPL depending on build; verify distribution terms.
- c2pa-python: verify license.

## Recommendations

- Run `pip-licenses` and `license-checker` in CI.
- Generate SBOM (CycloneDX) per release.
