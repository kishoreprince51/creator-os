# Third-Party License Audit

Audit date: 2026-12-14. Sources are the `LICENSE` files in `reference/` at clone time.

| Project | License | Copied into CreatorOS? | Obligation |
|---|---|---|---|
| gitroomhq/postiz-app | AGPL-3.0 | No | None, because no code is copied. AGPL network copyleft would apply if merged. |
| OpenMontageInc/OpenMontage | AGPL-3.0 | No | None, because no code is copied. Pipeline order is an idea, not a copy. |
| crates/mission-control-dashboard | MIT | No | None. If code were copied, the MIT notice would be required. |
| langflow-ai/langflow | MIT | No | None. Not used. |
| getopenpost/openpost | AGPL-3.0 | No | None. Not used. |

## Rules applied

1. AGPL projects are read for patterns only. No file, snippet or asset is copied.
2. MIT projects are also read for patterns. If a future change copies MIT code, the
   copyright notice and permission text must be added to `THIRD_PARTY_NOTICES.md`.
3. `reference/` is git-ignored, so clones never ship in the repository or the installer.
4. Runtime dependencies keep their own licenses. The new code adds no dependency:
   the workflow engine uses only the Python standard library and packages already present.

## Existing dependency licenses

The application already depends on FastAPI, SQLAlchemy, Pydantic, httpx, cryptography,
Next.js, React and Tailwind CSS. Their licenses are unchanged by this branch.
Model and dataset licenses are tracked separately in `docs/MODEL_AND_DATASET_LICENSES.md`
and `docs/AI_MODEL_LICENSING.md`.

## Action items

- If any AGPL code is ever copied, the whole CreatorOS service must be released under
  AGPL-3.0. Do not do this without an explicit owner decision.
- Keep `reference/` out of release artifacts. The build scripts copy only `frontend/out`
  and the backend package.
