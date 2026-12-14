# Repository Feature Matrix

Legend: **Y** = present and working in the repository, **P** = partial, **N** = absent.
"CreatorOS" describes the state before this integration branch, plus the new workflow engine.

| Capability | CreatorOS | Postiz | OpenMontage | Mission Control | Langflow | OpenPost |
|---|---|---|---|---|---|---|
| Multi-platform composer | P (campaign API) | Y | N | N | N | P |
| OAuth connect per account | Y (`/publishing/accounts/connect`) | Y | N | N | N | Y |
| Encrypted token storage | Y (Fernet) | Y | N | N | N | P |
| Account health and reconnect | Y | Y | N | N | N | P |
| Publishing calendar | Y (new `/publishing/calendar`) | Y | N | N | N | Y |
| Per-destination job status | Y | Y | N | N | N | P |
| Idempotent submit | Y (idempotency key) | P | N | N | N | N |
| Retry and cancel | Y | Y | N | N | N | P |
| Platform verification record | Y | P | N | N | N | N |
| Agent registry | Y | N | N | Y | N | N |
| Agent live status | Y (tasks + polling) | N | N | Y (SSE) | N | N |
| Task dependencies | Y (`task_dependencies`) | N | P | P | Y | N |
| Ordered production pipeline | Y (new workflow engine) | N | Y | N | Y | N |
| Pipeline checkpoints and resume | Y (stage records + resume) | N | Y | N | P | N |
| Research stage | Y (GitHub, HF, arXiv connectors) | N | Y (skills) | N | N | N |
| Script generation | Y (local LLM) | N | Y | N | P | N |
| Voice generation | Y (Windows SAPI) | N | Y | N | N | N |
| Image/video generation | P (provider registry, none configured) | N | Y (providers) | N | P | N |
| Subtitles | Y (faster-whisper) | N | Y | N | N | N |
| FFmpeg render | Y (editor/assembly) | N | Y | N | N | N |
| Content moderation | Y (rule engine, hard blocks) | N | P | N | N | N |
| Approval gate | Y | N | P | N | N | N |
| Audit trail | Y | P | N | P | N | N |
| Visual workflow editor | N | N | N | N | Y | N |
| Multi-tenant isolation | Y (workspace id) | Y | N | P | P | P |

## Reading of the matrix

- CreatorOS already covers publishing, governance and audit better than the candidates.
- The real gaps were **orchestration** (Manager planned but did not execute) and
  **interface** (25 flat pages, no command centre).
- Postiz is the strongest UX reference. OpenMontage is the strongest pipeline reference.
- No candidate fills the missing image/video provider. That stays `NOT_CONFIGURED` until
  the Boss adds a provider.
