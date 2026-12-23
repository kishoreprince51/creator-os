# Creator OS — Video Generation Engine

Architecture audit, gap analysis, implementation report, provider comparison, hardware/cost report and startup instructions. Verified 2026-12-22.

## 1. Per-workflow status

| Workflow | Status | Evidence |
|---|---|---|
| Faceless video (free local) | **PASS** | Real render through the API and browser: H.264/AAC MP4 1280x720, 5.0 s, QA PASS, thumbnail, subtitles, uploads, edit/re-render, approvals. Sample: `docs/samples/faceless_sample.mp4`. |
| Text-to-video | **BLOCKED** | Adapters (ComfyUI, Replicate, fal) are implemented and wired; no provider is configured on this machine. Job honestly ends `FAILED` with `error_code=PROVIDER_NOT_CONFIGURED` and a BLOCKED message. No generation was simulated. |
| Image-to-video | **BLOCKED** | Same; a real PNG upload is validated and stored, then the job ends `FAILED` `/ BLOCKED` before any animation claim. |

BLOCKED is an honest external-dependency state, not an implementation claim of success. Once `COMFYUI_URL` + workflow JSON, or `REPLICATE_API_TOKEN` + model + price, or `FAL_KEY` + model + price are configured, the same job endpoints run end to end; those live paths were not executed here.

## 2. Existing architecture audit

Creator OS already had a large, layered FastAPI backend (`backend/app`) and a Next.js app router frontend (`frontend/src/app`):

| Area | Existing pieces found | Reused / relation to new engine |
|---|---|---|
| Agents / orchestration | `manager.py`, `routers/research.py`, `models/agent.py`, agent runs/tasks | Preserved; video jobs are exposed for Boss and agents through the same API/auth. |
| Prior video layers | `video_engines.py`, `comfyui_provider.py`, `production_pipeline.py`, `video_ai.py`, `production.py`, `assembly.py`, `routers/video_production.py`, `models/pipeline.py`, `models/video_ai.py` | Preserved unchanged; new engine does not duplicate their tables. New `video_jobs` table is the durable job store for the three workflows. |
| Media / FFmpeg | `ffmpeg_skill_adapter.py` (`probe`, `fit`, `join`, `caption`, `render`), `ffmpeg_service.py`, `media_storage.py` | Reused directly by the faceless and assembly pipelines. |
| Media assets / validation | `media_service.create_asset`, `media_validation.py`, `models/media.py` (`MediaAsset`) | Reused for uploads and asset library; stricter image format/extension check added in the new upload route. |
| Speech / subtitles | `speech_adapter.py` (`srt_from_script`, `write_srt`), `autonomous_pipeline.py` script/cards/TTS helpers | `srt_from_script`/`write_srt` reused; deterministic script builder reused/adapted; TTS/LLM remain opt-in. |
| QA | older `render_verification_service.py` | Kept; new `video_quality.py` adds comprehensive output QA (decode, streams, black frames, audio level/clipping, thumbnails). |
| Jobs / recovery | `WorkflowRun`, `AutomationCycle`, `ProductionPipelineRun` with startup recovery | New `VideoJob` does not reuse their tables; startup recovery follows the same lifespan pattern. |
| Provider/model registry (existing) | `provider_manager.py`, `GenerationProvider`/`GenerationModel` (credential management) | Kept for the older AI-director features; the new `video_providers.py` is a focused adapter registry for video generation modes. |
| Publishing / approvals | `publishing.py`, `publishing_adapters.py`, `Approval` model | Publishing is not triggered automatically. Final/publish approval records use `Approval` (`VIDEO_FINAL`). |
| Hardware | `hardware.py` (`detect_all`) | Reused; added Windows ctypes RAM fallback (psutil is absent) and a video-engine hardware report. |
| Frontend | `frontend/src/app/(app)/video-production/page.tsx` (probe/scenes/pipeline UI), `lib/api.ts`, sidebar layout | Preserved. New `/video-studio` page and `api.videoEngine` added. |
| Database migrations | Alembic config/versions exist but the `alembic` package is **not installed**; startup uses `Base.metadata.create_all` and logs `No module named 'alembic.config'` (pre-existing) | New table is created by `create_all`; explicit SQL migration shipped at `docs/VIDEO_ENGINE_MIGRATION.sql`. |
| Tests | `backend/tests/*` incl. `test_video_production.py`, `test_video_ai.py`, `test_workflow.py`, `test_autonomous.py` | New `tests/test_video_engine.py` (7 tests). Existing suites still pass. |

## 3. Gap analysis (what was missing)

1. No single durable job record covering queue state, progress, errors, QA, output and cost for video workflows.
2. No faceless engine that produces a real captioned video from uploads/local cards using FFmpeg without an LLM or paid API.
3. No provider abstraction for text-to-video / image-to-video with independent configuration, health and honest blocked reasons.
4. No cost gate: paid APIs could be called without an estimate/approval.
5. No output-level QA (API success was the only signal in older paths) and no thumbnails for the new flow.
6. No Video Studio UI with creation, assets, provider status, job monitor, editor and Boss approvals.
7. No real media upload validation specific to images/audio for video creation.
8. No restart recovery for video jobs; no interrupt/retry/cancel semantics specific to this pipeline.
9. No documented comparison of providers with verified API sources and licensing.

## 4. Implemented architecture

```
Boss (Video Studio / API)
  -> routers/video_engine.py              (auth: Boss; workspace scoping)
  -> services/video_jobs.py               (VideoJobService / VideoOrchestrator / CostEstimator)
       -> services/video_providers.py     (VideoProviderRegistry + adapters)
       -> services/video_quality.py       (VideoQualityService: ffprobe/ffmpeg QA + thumbnail)
       -> services/ffmpeg_skill_adapter.py (MediaProcessingService: fit/join/caption/render)
       -> services/speech_adapter.py      (SubtitleService: SRT)
       -> services/media_service.py       (AssetManagementService)
       -> models/video_engine.py          (VideoJob, table video_jobs)
  -> Approval records (VIDEO_FINAL) -> Boss approve/reject/revision -> publish approval flag
```

Component mapping to the requested responsibilities:

| Requested role | Implementation |
|---|---|
| VideoOrchestrator | `video_jobs.execute_job` (state machine, stage logging, cancellation, error mapping) |
| VideoGenerationService | `video_providers.*.generate` (ComfyUI / Replicate / fal) called per scene by `_generate_scenes` |
| VideoProviderRegistry | `video_providers.PROVIDERS`, `list_providers`, `get_provider` |
| TextToVideoService / ImageToVideoService | `video_jobs._generate_scenes` + `_assemble_generated` with mode validation and i2v motion check |
| FacelessVideoService | `video_jobs._render_faceless` (+ `_build_narration`, `_make_card`, `_split_scenes`) |
| MediaProcessingService | `ffmpeg_skill_adapter` + `_render_faceless` transitions/audio mix |
| AudioGenerationService | deterministic narration text; optional uploaded voiceover/music; opt-in LLM/TTS flags; no model downloads |
| SubtitleService | `speech_adapter.srt_from_script` / `write_srt` + `ffmpeg_skill.caption` |
| VideoQualityService | `video_quality.analyze_video` / `make_thumbnail` |
| VideoJobService | `create_job`, `execute_job`, `enqueue_job`, `process_queue`, `cancel_job`, `retry_job`, `edit_job`, `recover_interrupted_video_jobs` |
| AssetManagementService | existing `media_service` + `/video-engine/assets` endpoints |
| VideoCostEstimator | `video_jobs.estimate` / `create_job` cost gate |

### Durable job model (`video_jobs`)

`id, workspace_id, user_id, project_id, workflow_type, provider, prompt, input_assets, parameters, status, progress, stage, error, error_code, scene_plan, scene_outputs, output_path, thumbnail_path, output_checksum, qa_report, approval_id, approval_status, publish_approval_id, publish_approved, cost_estimate, cost_actual, currency, cost_approved, cancel_requested, attempt, logs, created_at, started_at, completed_at, updated_at`.

States: `QUEUED -> RUNNING -> SUCCEEDED | FAILED | CANCELLED` (a cancelled job goes back to `QUEUED` with `attempt+1` on retry; failed jobs retry the same way). Startup recovery marks orphaned `RUNNING`/`QUEUED` jobs `FAILED` with `error_code=INTERRUPTED` so they can be retried; completed output metadata is preserved. Duplicate execution is prevented by an in-process active-job map plus status checks (a `RUNNING` job cannot be started twice). Running FFmpeg subprocesses are tracked and killed on cancel.

### Faceless pipeline (free, no paid API)

1. Narration: user script (`parameters.script`) or prompt, split into scene texts; if neither, deterministic template from the topic. Optional local LLM only when `AUTOMATION_LLM_SCRIPT=true` (off by default).
2. Visuals: uploaded image assets in `parameters.scene_images` (validated in the workspace), or generated PNG title cards via PIL.
3. Audio: uploaded voiceover (its real ffprobe duration drives the timeline) and/or music; otherwise a silent AAC track. Music is mixed with FFmpeg `amix`/volume. Optional SAPI TTS only when `AUTOMATION_TTS_ENABLED=true`.
4. Assembly: each scene is fitted (scale+pad) to the target resolution; `xfade` transitions (`fade`/`wipe`) or concatenation (`cut`); audio is trimmed to the final duration.
5. Subtitles: SRT written from scene texts and burned in via `ffmpeg_skill.caption` (font size / position configurable).
6. QA: `video_quality.analyze_video` then thumbnail. Failure sets `FAILED`; the output is never marked successful if QA fails.

### Text-to-video / image-to-video

- Scene plan: prompt (plus optional script) split into N scene prompts; i2v requires an existing workspace image asset; output dimensions/aspect from parameters.
- Provider per scene -> downloaded real file -> ffprobe validation (video stream) -> normalize with `fit` -> `join` -> final `render` -> audio/subtitle options where supported -> QA -> for i2v a first-vs-last-frame hash motion check (warning if identical).
- Provider timeouts come from `VIDEO_PROVIDER_TIMEOUT_SECONDS` (default 300) and per-request timeouts in the adapters. Provider failures are `FAILED`/`PROVIDER_ERROR`, never `SUCCEEDED`.

### Providers and verified sources

| Provider | Type | Modes | Resolutions | Duration limits (config) | Est. cost | Configuration | API source verified |
|---|---|---|---|---|---|---|---|
| `local_faceless` | local | faceless | 1920x1080, 1080x1920, 1080x1080, 1280x720, 720x1280 + custom | 3–600 s | free (local CPU) | always configured (FFmpeg/ffprobe on PATH) | FFmpeg local tooling |
| `comfyui` | local | text_to_video, image_to_video | 1280x720, 720x1280, 1024x576, 512x512 | 1–10 s per scene (workflow dependent) | free (local GPU/CPU) | `COMFYUI_URL`, optional `COMFYUI_API_KEY`, `COMFYUI_T2V_WORKFLOW`, `COMFYUI_I2V_WORKFLOW` (workflow JSON files/paths) | ComfyUI server API `/prompt`, `/history/{prompt_id}`, `/view` — https://github.com/Comfy-Org/ComfyUI |
| `replicate` | cloud | text_to_video, image_to_video | 1920x1080, 1080x1920, 1280x720, 720x1280 | 1–10 s per scene | paid per second; requires `REPLICATE_PRICE_PER_SECOND_USD` | `REPLICATE_API_TOKEN`, `REPLICATE_T2V_MODEL` / `REPLICATE_I2V_MODEL` (owner/model or version id), optional `REPLICATE_INPUT_JSON`, `REPLICATE_IMAGE_FIELD` | Predictions API `POST /v1/predictions`, `POST /v1/models/{owner}/{name}/predictions`, poll prediction `urls.get`, fetch output URL — https://replicate.com/docs/reference/http |
| `fal` | cloud | text_to_video, image_to_video | 1920x1080, 1080x1920, 1280x720, 720x1280 | 1–10 s per scene | paid per second; requires `FAL_PRICE_PER_SECOND_USD` | `FAL_KEY`, `FAL_T2V_MODEL` / `FAL_I2V_MODEL` | Queue API `POST https://queue.fal.run/{model}`, status/result polling — https://fal.ai/docs/api-reference/inference-api/queue/status |

Notes and honest limits of this comparison:

- No provider offers an assumed free API tier here. Replicate/fal are paid, metered APIs; model prices and licenses vary per model and are **not hardcoded** — the operator must set the price env var, otherwise paid jobs are refused with `PRICE_NOT_CONFIGURED`.
- fal model IDs, input schemas, output shapes and regional availability differ per model; the adapter follows the queue API and is configurable by env. If a model returns a different output key, the adapter scans the JSON for video URLs. This was not exercised against live fal/replicate (no keys).
- ComfyUI is GPL-3.0; model weights (LTX Video etc.) have their own licenses and VRAM requirements — check before downloading. No workflow or model was auto-downloaded.
- LTX-Video (https://github.com/Lightricks/LTX-Video) is not integrated directly; it can be run behind a local ComfyUI workflow if hardware permits. This machine does not permit it (3 GB VRAM).

### API endpoints (`/api/v1/video-engine`)

| Method & path | Purpose |
|---|---|
| `GET /status` | hardware report, provider list, workflow availability, limits, job counts |
| `GET /providers`, `GET /providers/{name}/health` | registry and health check |
| `POST /estimate` | cost estimate for provider/workflow/duration (`known`, `approval_required`, `within_spending_limit`) |
| `POST /assets/upload` (multipart `kind=image|audio`) | strict upload: extension allowlist, size cap (20 MB image / 100 MB audio), PIL decode + format-vs-extension match, magic-byte validation, Boss auth, workspace scoped |
| `GET /assets` | workspace asset library (images, audio, video) |
| `POST /jobs` | validate, cost gate (HTTP 402 for cloud without price/limit/approval), create `QUEUED` job; optional `start_async` |
| `GET /jobs`, `GET /jobs/{id}` | persisted list/detail |
| `POST /jobs/{id}/run` | execute synchronously with status checks and concurrency limit |
| `POST /jobs/{id}/enqueue`, `POST /jobs/process-queue` | background thread execution / process queued jobs |
| `POST /jobs/{id}/cancel` | cancel queued or signal running job (kills tracked FFmpeg child) |
| `POST /jobs/{id}/retry` | requeue `FAILED`/`CANCELLED` jobs (`attempt+1`), optional immediate run |
| `PATCH /jobs/{id}` | editor: scene order, scene images/texts, voiceover, music, subtitles, transition; returns job to `QUEUED` for re-render |
| `POST /jobs/{id}/approval` | Boss final approve/reject/request_revision; publish approval only after final `APPROVED` |
| `GET /jobs/{id}/output`, `/thumbnail` | auth via Bearer, cookie or `?token=`; workspace membership enforced; path constrained to storage root |

### Frontend — Video Studio (`/video-studio`)

New page wired to real actions only: workflow tabs (faceless / text-to-video / image-to-video), provider select filtered by mode and showing blocked reasons, prompt/script, aspect ratio, resolution, duration, scene count, subtitles, transition, image/audio uploads with asset library and "Use" selection, cost estimate + explicit paid-cost checkbox, job creation that enqueues and polls real state, job queue with progress/stage/errors and Run/Cancel/Retry/View, video preview + download + thumbnail, QA/scene/log details, Boss approve/reject/request revision/approve publishing, and a faceless editor (scene order, images, texts, voiceover, music, transition, subtitles) that PATCHes and re-renders. Sidebar entry "Video Studio" added; existing "Video Production" page intact. Screenshot: `docs/screenshots/video_studio_e2e.png`.

## 5. Cost and hardware compatibility report

Rechecked 2026-12-22 via `GET /video-engine/status` (`docs/VIDEO_ENGINE_EVIDENCE.json`):

- CPU: AMD64 family 23, 8 logical cores; Windows 10 (build 26300).
- RAM: 6.3 GB total; only ~0.73 GB free at check time (87% used).
- GPU: NVIDIA GeForce GTX 1050, 3072 MiB VRAM (~2.9 GB free), driver 581.83.
- Disk: 29.9 GB free of 254.7 GB.
- FFmpeg 9.1 + ffprobe on PATH; NVENC/QSV/VAAPI capabilities reported by FFmpeg.
- Recommendation: `recommended_max_concurrent_jobs=1`; `local_generative_video_recommended=false`.

Interpretation: modern text-to-video/image-to-video models (typically 8–24 GB+ VRAM, large downloads) are not compatible with this machine. No large model was downloaded. The engine stays CPU-friendly for faceless rendering at max concurrency 1 and reports local generative video as unavailable; cloud providers are optional and require explicit paid approval. The default `VIDEO_SPENDING_LIMIT_USD=0` guarantees no automatic paid calls.

## 6. Security and licensing

- Upload route: Boss auth, workspace scoping via `create_asset`, 20 MB/100 MB caps, extension allowlist, magic-byte MIME check, PIL `verify()` + actual format vs extension check (rejects PNG bytes named `.webp`), rejects undecodable files.
- Path safety: all FFmpeg inputs/outputs are relative to `storage_root()` and validated by `ffmpeg_skill_adapter`; output/thumbnail serving resolves and enforces `relative_to(storage_root())`; no user-supplied filenames used as storage paths (`create_asset` generates UUID names). Asset IDs are looked up inside the authenticated workspace; foreign IDs are rejected before job creation.
- FFmpeg arguments are passed as lists (no shell interpolation) in `video_jobs`/`video_quality`; subtitle text is written to a file, not embedded in a filter string.
- Secrets: provider keys only read from env in the backend; never returned in provider descriptors, job JSON, logs or frontend; error messages use configuration hints, not key values.
- Auth: job creation/run/cancel/retry/edit/approval and uploads require Boss (`require_boss`); outputs require a valid token and workspace membership (or superuser).
- Audit: job `logs` persist stage transitions, errors, provider action summaries and approvals. Existing global audit infrastructure is untouched.
- Licensing: built-in faceless engine is project code on FFmpeg (LGPL/GPL depending on build — verify distribution terms); ComfyUI GPL-3.0; Replicate/fal commercial SaaS with model-specific licenses and terms; no restricted assets bundled.

## 7. Known limitations

1. Text-to-video and image-to-video are BLOCKED on this machine: no ComfyUI server/workflows, no cloud keys. Adapters are implemented from documented APIs but live paid calls were not made. The first real cloud call should be verified with a small single-scene job.
2. Cloud adapter response parsing is best-effort over documented shapes (fal queue output keys can vary by model; Replicate output may be a URL or list). Price is operator-supplied, not fetched dynamically.
3. Background execution uses daemon threads inside the API process (no Celery/Redis worker required). Jobs survive restart, but a job interrupted mid-run becomes `FAILED/INTERRUPTED` and must be retried; in-flight FFmpeg work is not resumed. Concurrency is enforced per process only.
4. Startup logs a pre-existing Alembic warning because the `alembic` Python package is not installed; tables are created with `create_all` and SQL migration file is provided for PostgreSQL.
5. The editor supports faceless scene reorder/replacement/text/voiceover/music/transition and re-render; generated t2v/i2v jobs must be re-created to change prompts (no in-place scene replacement for provider clips).
6. Optional LLM scriptwriting and SAPI TTS are opt-in and were not used in verification; voiceovers are uploaded audio or silent tracks in the tested flow. Local image generation and stock footage integration were not added (no compatible local image model on 3 GB VRAM; stock providers require keys/licenses).
7. Subtitle timing is estimated proportionally from scene text lengths (no speech-to-text alignment; faster-whisper is not installed and no model was downloaded). Audio/video sync is based on timeline trimming and checked by duration/QA, not word-level alignment.
8. Motion Canvas was evaluated and not integrated (extra Node render runtime, no need for current FFmpeg-based output); OpenTimelineIO and PySceneDetect remain available for the older production flows and were not required by this engine.
9. Browser verification covered the UI flow with generated cards and uploads through the asset library API, not file-picker upload clicks (file input cannot be driven by the preview tool); upload validation is covered by API tests.
10. No real publishing was performed; publish approval is recorded on the job only.

## 8. Database migration

- Automatic: `Base.metadata.create_all` on startup creates `video_jobs`.
- Explicit PostgreSQL: `psql "$DATABASE_URL" -f docs/VIDEO_ENGINE_MIGRATION.sql` (rollback: `DROP TABLE IF EXISTS video_jobs;`).
- Columns match `backend/app/models/video_engine.py`.

## 9. Deployment and startup

Prerequisites: Python 3.11, Node 18+, FFmpeg and ffprobe on PATH. No cloud keys are required for faceless video.

```bash
# Backend (from backend/)
python -m venv .venv && source .venv/Scripts/activate   # Windows Git Bash; use .venv/bin/activate on Linux/macOS
pip install -r requirements.txt
cp .env.example .env        # edit SECRET_KEY / DATABASE_URL; leave provider keys empty for free local mode
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Frontend (from frontend/)
npm install
# .env.local: NEXT_PUBLIC_API_URL=http://127.0.0.1:8000/api/v1
npm run dev                 # http://127.0.0.1:3000, log in as Boss, open "Video Studio"
```

If port 8000 already has another backend, start this one on another port and set `NEXT_PUBLIC_API_URL` to it; add the frontend origin to `CORS_ORIGINS` in the backend env. Next.js allows one dev server per project directory.

Enable optional providers (never required):

```bash
# ComfyUI (local, free)
COMFYUI_URL=http://127.0.0.1:8188
COMFYUI_T2V_WORKFLOW=t2v_api_workflow.json
COMFYUI_I2V_WORKFLOW=i2v_api_workflow.json
# Replicate (paid, explicit approval)
REPLICATE_API_TOKEN=...        # backend env only
REPLICATE_T2V_MODEL=owner/model
REPLICATE_PRICE_PER_SECOND_USD=...   # required
VIDEO_SPENDING_LIMIT_USD=5
# fal (paid, explicit approval)
FAL_KEY=...
FAL_T2V_MODEL=owner/model
FAL_PRICE_PER_SECOND_USD=...
```

The full env template is `backend/.env.example` (no real credentials). Verify an installation:

```bash
cd backend
python -m pytest tests/test_video_engine.py -q       # ~73 s, real FFmpeg renders
python scripts/run_video_engine_e2e.py               # regenerates docs/VIDEO_ENGINE_EVIDENCE.json + docs/samples/
cd ../frontend && npx tsc --noEmit && npm run build
```

See `docs/VIDEO_ENGINE_TEST_REPORT.md` for results, evidence files and the browser run.
