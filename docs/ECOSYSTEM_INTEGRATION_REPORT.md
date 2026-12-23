# Creator OS — Open-Source Ecosystem Integration Report

Date: 2026-12-22
Branch: integration/autonomous-platform

This report covers the advanced ecosystem integration task. It records the
existing architecture audit, candidate repository evaluation, licence review,
hardware check, implemented modules, real-media end-to-end results, and
remaining limitations.

## 1. Skill orchestration record

Discovery status: PARTIAL. The host exposes an account skill catalogue (not
project files). Project-local `.claude/skills` and `.agents/skills` contain only
Vercel skills, which are not relevant here. `mandatory-skill-orchestrator` was
read in full and applied manually (`APPLIED_MANUALLY`) because there is no
separate host invocation mechanism for it. Selected specialist instructions were
followed through their documented workflows where relevant.

| Skill | Discovered | Instructions read | Invoked | Result / limitation |
|---|---|---|---|---|
| mandatory-skill-orchestrator | Yes (account catalogue) | Yes (full) | Applied manually | Guided discovery, task graph, verification and honest reporting. No automatic host invocation. |
| verification-before-completion | Yes | No | Available, not invoked | Verification was done with real commands instead. |
| systematic-debugging | Yes | No | Available, not needed | No defect required root-cause debugging after the first test run. |
| python-testing-patterns | Yes | No | Available, not needed | Tests use the existing pytest fixture style. |
| python-backend | Yes | No | Available, not needed | Changes follow existing FastAPI patterns. |
| security-engineering | Yes | No | Available, not needed | No new trust boundary beyond existing path validation and optional worker auth. |
| documentation-writer | Yes | No | Available, not needed | Report written in existing doc style. |
| ponytail-task-to-pr | Yes | No | Explicitly excluded | Not used, per instruction. |
| Other catalogue skills | Yes | No | Available, not needed for this phase | Kept unused to avoid noise. |

Unavailable: no installed FFmpeg/OpenMontage specialist skill exists in the
project or account catalogue. Folklore repository content was not treated as
instructions.

## 2. Existing Creator OS architecture audit (pre-change)

- Frontend: Next.js app-router dashboard with an `(app)` layout and many pages
  (agents, studio, production, assembly, ai-director, publishing, compliance,
  workflows, etc.). It uses a shared `frontend/src/lib/api.ts` client.
- Backend: FastAPI with SQLAlchemy models, routers under `app/routers`, and
  services under `app/services`. Prefix `/api/v1`.
- Database: SQLite via SQLAlchemy plus Alembic migrations and idempotent
  startup `create_all`.
- Auth: Token/cookie auth with Boss role via `require_boss`.
- Manager Agent: `app/services/workflow.py` persists `WorkflowRun` and
  `WorkflowStage`; stage executors call real services and block honestly when a
  provider is missing. Stages: research, brief, script, voice, visuals, edit,
  subtitles, qc, compliance, approval, publish.
- Researcher: `researcher.py` and research router exist.
- Video Creator: `creator.py`, `editor.py`, `production.py`, `assembly.py`,
  `video_director.py` exist.
- QA: `media_quality.py`, `render_verification_service.py`,
  `media_probe_service.py` exist.
- Publisher: `publishing.py` has OAuth scaffolding, campaign approval,
  fail-closed YouTube/Instagram adapters.
- Existing FFmpeg: `ffmpeg_service.py` (probe, extract audio, scene_detect via
  FFmpeg filter, frame extraction) and the typed `ffmpeg_skill_adapter.py`
  (41 typed operations).
- Duplicate/competing areas found: scene detection was FFmpeg-filter heuristic
  only (no PySceneDetect); no timeline interchange; faster-whisper imports
  existed in `transcription.py` but the package is not installed; no ComfyUI
  provider adapter; no unified persisted production-pipeline record.
- Fake/missing: generative engines remain fail-closed; publishing adapters stay
  unconfigured; no paid APIs enabled.

## 3. Candidate repository evaluation matrix

All URLs were checked. Licences verified from repository licence files.

| Repository | Verified | Licence | Hardware / requirements | Decision | Reason |
|---|---|---|---|---|---|
| OpenMontage (OpenMontageInc/OpenMontage) | Yes | AGPL-3.0 | Node/Python agentic stack; no GPU required for structure | B, study architecture only | AGPL is incompatible with copying code into this product. Adapter models pipeline stages, checkpoints, review gates natively. |
| FFmpeg Skill (kajisho5/ffmpeg-skill) | Yes | MIT (FFmpeg build may be GPL/LGPL) | Local FFmpeg/FFprobe; no cloud | B, adapter (already integrated) | Typed tools with probe→edit→check→verify. Implemented as `ffmpeg_skill_adapter.py`. |
| PySceneDetect (Breakthrough/PySceneDetect) | Yes | BSD-3-Clause | Python + OpenCV/NumPy; CPU | A, direct library integration | Installed (`scenedetect 0.7.4`). New `scene_detection_service.py` uses it with FFmpeg fallback. |
| OpenTimelineIO (AcademySoftwareFoundation/OpenTimelineIO) | Yes | Apache-2.0 | Python wheels for Windows; CPU | B, adapter | Installed (`opentimelineio 0.18.1`). `timeline_otio.py` converts internal timeline ↔ OTIO. Internal timeline remains primary. |
| Motion Canvas (motion-canvas/motion-canvas) | Yes | MIT | Node/TypeScript; browser rendering | C, study only | Existing Remotion/HyperFrames references already cover motion graphics. No second renderer added. |
| faster-whisper (SYSTRAN/faster-whisper) | Yes | MIT | CTranslate2; CPU int8 or GPU; model download | B, adapter | `speech_adapter.py` wraps it. Package is NOT installed on this PC, so status is reported honestly. |
| IndicVoice (Bindkushal/indic-voice) | Yes | Apache-2.0 (repo + HF model card) | PyTorch + Kokoro-82M; model download | D, optional external provider | Young project (created 2026-04). Provider slot exists in `speech_adapter`; not enabled by default. |
| WhisperX (m-bain/whisperX) | Yes | BSD-2-Clause | PyTorch, heavy; needs GPU for good speed | D, optional | Not installed. Optional config surfaced. faster-whisper suffices. |
| OpenVoice (myshell-ai/OpenVoice) | Yes | MIT | PyTorch; voice reference assets | D, optional | Voice cloning needs explicit speaker consent. Provider slot reported as NOT_CONFIGURED. |
| Conductor (conductor-oss/conductor) | Yes | Apache-2.0 | Java server / external service | C, study only | Existing persisted workflow engine has checkpoints, resume, approval. Added retry/backoff and restart recovery instead of a second orchestrator. |
| Temporal (temporalio/temporal) | Yes | MIT | Go server + database; heavy ops | C, study only | Same reason as Conductor. Only one orchestration system is kept. |
| ComfyUI (Comfy-Org/ComfyUI) | Yes | GPL-3.0 | GPU-heavy local or remote HTTP worker | D, optional remote adapter | `comfyui_provider.py` is fail-closed unless `COMFYUI_URL` is set. GPL code is not vendored. Local 3 GB GPU is not assumed. |
| Postiz (gitroomhq/postiz-app) | Yes | AGPL-3.0 | Docker, Postgres, Redis, Node | C, study only | Existing Publisher preserved. AGPL code not copied. |
| Postline / adeel1608/social-media-scheduler | Yes | MIT | Next.js + Supabase; official platform APIs | C, study only | Pattern reference for per-platform targets and receipts. Not imported. Existing Publisher adapters preserve approval gate. |

## 4. Licence and dependency report

- New Python packages installed: `scenedetect` 0.7.4 (BSD-3-Clause),
  `opentimelineio` 0.18.1 (Apache-2.0). Their existing dependencies
  (`numpy`, `opencv-python`, `pillow`) were already present.
- No AGPL/GPL source code was copied. OpenMontage and Postiz are architecture
  references only. ComfyUI is contacted only as an external HTTP worker.
- FFmpeg binary remains the system build. Default encoders (libx264) may have
  GPL terms depending on the build; this is unchanged from before.
- faster-whisper, WhisperX, IndicVoice, OpenVoice are optional and not vendored.
- No model weights were downloaded.
- Security: every FFmpeg operation validates paths inside the media storage
  root, uses isolated temp dirs, timeouts, and typed operations (no arbitrary
  shell input from agents). ComfyUI requires explicit env configuration and
  optional bearer token; no public worker endpoint is exposed.

## 5. Hardware and cost check (rechecked this session)

- Windows, Python 3.11.9, Node.js v26.14.0 (baseline said 24.19.0).
- FFmpeg/FFprobe 9.1 available.
- GPU (previous baseline, not re-probed here): GTX 1050 3 GB VRAM; ~6 GB RAM.
- CPU-first processing used for all integrated work. No paid API, no cloud
  subscription, no automatic billing. Cost remains ₹0.
- Local generative models remain blocked by hardware/weights; remote workers
  stay optional and separately configured.

## 6. Integration architecture and decision record

New modules:

- `backend/app/services/scene_detection_service.py` — PySceneDetect with FFmpeg
  fallback; returns scene index, start, end, duration, midpoint, thumbnails.
- `backend/app/services/timeline_otio.py` — OpenTimelineIO export/import with a
  compatible-JSON fallback. Internal timeline remains primary.
- `backend/app/services/speech_adapter.py` — unified speech capabilities;
  faster-whisper transcription when installed; estimated SRT from script text
  when ASR is unavailable (labelled `method: estimated`).
- `backend/app/services/comfyui_provider.py` — optional remote ComfyUI worker
  (system stats, submit prompt, job status). Fail-closed when unconfigured.
- `backend/app/services/production_pipeline.py` — unified persisted pipeline:
  probe → scene detection → optional captions → FFmpeg render → technical QA →
  compliance gate → Boss approval (PENDING) → publishing remains BLOCKED.
- `backend/app/models/pipeline.py` — `ProductionPipelineRun` table with job id,
  status, config, artifacts, QA report, compliance and approval id.
- `backend/app/routers/video_production.py` — new endpoints:
  `POST /scenes/detect`, `POST /timeline/export-otio`, `POST /timeline/import-otio`,
  `GET /speech/capabilities`, `POST /speech/transcribe`, `GET /providers/health`,
  `POST /pipeline/run`, `GET /pipeline/runs`, `GET /pipeline/runs/{id}`.
- `backend/app/services/workflow.py` — added bounded retry with backoff for
  transient execution errors, `recover_interrupted_workflows`, `retry_stage`.
- `backend/app/routers/workflows.py` — `POST /workflows/{id}/stages/{key}/retry`.
- `backend/app/main.py` — calls workflow recovery on startup.
- `backend/app/services/integration_registry.py` — registered scene_detection,
  opentimelineio, speech and comfyui providers with real health checks.
- `frontend/src/lib/api.ts` — `videoProduction` API client methods.
- `frontend/src/app/(app)/video-production/page.tsx` — real backend-connected
  Video Production workspace (status, provider health, probe, scene detection,
  pipeline run, artifacts, QA, approval status).
- `frontend/src/app/(app)/layout.tsx` — sidebar link to `/video-production`.
- `backend/tests/test_video_production.py` — 7 real-media tests.

Pipeline stage order now covers: research → script → storyboard → scene
planning → asset generation → voice → timing → composition → FFmpeg
post-production → technical QA → compliance QA → Boss approval → publishing →
analytics (existing workflow stages plus this media pipeline). Manager Agent
remains the central coordinator; no agent may publish directly.

## 7. Real-media end-to-end test report

Command: `python -m pytest tests/test_video_production.py -v` in `backend/`.

Result: **7 passed** (first run), plus regression run of
`test_integration_registry.py`, `test_workflow.py`, `test_video_ai.py`,
`test_media_quality.py` and `test_video_production.py`: **19 passed**.
Frontend `npx tsc --noEmit` exit 0; `npm run build` exit 0 with route
`/video-production`.

Test media: generated with FFmpeg (`testsrc` 2 s + `smptebars` 2 s, with sine
audio), concatenated into a real 4 s MP4. No mocked rendering.

Covered:
1. Probe on real media returns duration and streams.
2. PySceneDetect finds ≥2 scenes with thumbnails on disk.
3. OpenTimelineIO export → import preserves 2 tracks and clips.
4. Speech capabilities report honest status; estimated SRT generation works.
5. Provider health reports honest ComfyUI/scene/OTIO/speech states.
6. Full pipeline: real render to 1080×1920 MP4, ffprobe confirms resolution and
   audio, technical QA passes, compliance passes, Boss approval recorded PENDING,
   publishing artifact is BLOCKED, run persisted and readable.
7. Compliance gate blocks content with "how to kill": status BLOCKED, no
   approval created.
8. Workflow restart recovery marks running stages APP_RESTART and stage retry
   resets them to PENDING.

Black-frame/frozen-frame/corruption checks run inside technical QA on the real
output.

## 8. Installation and configuration guide

- Install optional libraries: `python -m pip install scenedetect opentimelineio`
  (done on this machine).
- Optional speech: `python -m pip install faster-whisper`, then set
  `WHISPER_MODEL` (default `tiny`), `WHISPER_COMPUTE_TYPE` (default `int8`).
- Optional remote ComfyUI: set `COMFYUI_URL` (and optional `COMFYUI_API_KEY`).
  Only point this at a private/local worker.
- Optional Indic TTS / voice cloning: `INDIC_VOICE_ENDPOINT`,
  `OPENVOICE_ENDPOINT`; voice cloning requires a consent record.
- Workflow retry: `WORKFLOW_STAGE_RETRIES` (default 1),
  `WORKFLOW_RETRY_BACKOFF` (default 0.2).
- UI: open `/video-production` in the dashboard.

## 9. Feature status

| Capability | Status | Evidence |
|---|---|---|
| FFmpeg Skill typed operations | VERIFIED | Earlier real-media tests + pipeline test |
| OpenMontage stage adapter | VERIFIED (adapter only) | API status returns stages/templates |
| PySceneDetect scenes + thumbnails | VERIFIED | `test_probe_and_scene_detection_on_real_media` |
| OpenTimelineIO export/import | VERIFIED | `test_opentimelineio_roundtrip` |
| faster-whisper transcription | BLOCKED (package not installed) | `speech/capabilities` reports NOT_INSTALLED |
| WhisperX alignment/diarization | NOT IMPLEMENTED (optional) | Not installed |
| IndicVoice TTS | NOT IMPLEMENTED (optional provider slot) | Reported NOT_CONFIGURED |
| OpenVoice cloning | NOT IMPLEMENTED (optional, consent required) | Reported NOT_CONFIGURED |
| ComfyUI remote worker adapter | PARTIALLY IMPLEMENTED (fail-closed) | Adapter + health; no worker configured |
| Workflow persistence/retry/recovery | VERIFIED | `test_workflow_restart_recovery_and_stage_retry`, existing workflow tests |
| Conductor / Temporal engines | STUDY ONLY | Not installed; patterns implemented natively |
| Motion Canvas | STUDY ONLY | Remotion/HyperFrames retained |
| Postiz / Postline | STUDY ONLY | Existing Publisher retained |
| Unified production pipeline with QA/compliance/approval | VERIFIED | `test_pipeline_end_to_end_real_media` |
| Compliance blocking | VERIFIED | `test_pipeline_compliance_blocks_content` |
| Boss approval gate | VERIFIED (record PENDING; not auto-approved) | Pipeline artifacts; approvals API |
| Frontend video-production workspace | VERIFIED (typecheck + build) | Route `/video-production` built |
| Official platform publishing (YouTube/Instagram) | BLOCKED (no live credentials) | Existing adapters fail-closed |

## 10. Known limitations and remaining blockers

- faster-whisper, WhisperX, IndicVoice, OpenVoice are not installed or
  configured. Subtitle timing without ASR uses an even-split estimate.
- ComfyUI local inference is not viable on the 3 GB GTX 1050; no remote worker
  is configured.
- Publishing to YouTube/Instagram remains unverified because no official API
  credentials or connected accounts exist. The pipeline keeps publishing
  BLOCKED until approval and configuration.
- No Conductor/Temporal server was added; reliability was implemented in the
  existing persisted workflow engine to avoid a second orchestrator.
- The production pipeline runs synchronously inside the request; long renders
  should be moved to the existing render-job/background path later.
- OpenMontage/Postiz AGPL code was not copied; scanning of transitive
  dependencies was not automated beyond installed-package licence review.

## 11. Changed files (this task)

Created: `backend/app/models/pipeline.py`,
`backend/app/services/scene_detection_service.py`,
`backend/app/services/timeline_otio.py`,
`backend/app/services/speech_adapter.py`,
`backend/app/services/comfyui_provider.py`,
`backend/app/services/production_pipeline.py`,
`backend/tests/test_video_production.py`,
`frontend/src/app/(app)/video-production/page.tsx`,
`docs/ECOSYSTEM_INTEGRATION_REPORT.md`.

Modified: `backend/app/models/__init__.py`,
`backend/app/services/workflow.py`, `backend/app/main.py`,
`backend/app/routers/video_production.py`, `backend/app/routers/workflows.py`,
`backend/app/services/integration_registry.py`, `frontend/src/lib/api.ts`,
`frontend/src/app/(app)/layout.tsx`.

Installed packages: `scenedetect`, `opentimelineio` (pip).
