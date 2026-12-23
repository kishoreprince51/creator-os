# Creator OS Video Production Pipeline Guide (2026-12-22)

## 1. Pipeline Overview

The video production pipeline in Creator OS follows a durable job lifecycle from queued state through completion, with optional review/approval/retry cycles. The pipeline is orchestrated by the `VideoOrchestrator` (`video_jobs.py`) and depends on provider adapters for actual rendering.

## 2. Job Lifecycle States

| State | Description | Transitions |
|---|---|---|
| `QUEUED` | Job is waiting in the queue; not yet running | → `RUNNING` (via `execute_job` or `process_queue`) |
| `RUNNING` | Job is actively being processed | → `SUCCEEDED` (on completion)<br→ → `CANCELLED` (on user cancellation)<br→ → `FAILED` (on error) |
| `SUCCEEDED` | Job completed successfully; output available | → `PENDING` (boss approval)<br→ → `APPROVED` (after final approval)<br→ → `PUBLISHING` (after publish approval) |
| `FAILED` | Job failed due to error (provider error, render error) | → `QUEUED` (via `retry_job`)<br→ → `CANCELLED` (give up) |
| `CANCELLED` | Job was cancelled by user | — (terminal state) |

## 3. Pipeline Stages per Workflow

### 3.1 Faceless Workflow

```mermaid
flowchart TD
    QUEUED -->|execute_job| RUNNING
    RUNNING -->|_render_faceless| SUCCEEDED
    RUNNING -->|ProviderBlocked| FAILED
    RUNNING -->|ProviderFailed| FAILED
    RUNNING -->|Exception| FAILED
    SUCCEEDED -->|approval created| PENDING
    PENDING -->|approved| APPROVED
    APPROVED -->|publish_approved| PUBLISHING
    FAILED -->|retry_job| QUEUED
    CANCELLED -->|--| CANCELLED
    
    style SUCCEEDED fill:#e3f2fd,stroke:#1976d2,stroke-width:2px
    style FAILED fill:#ffebee,stroke:#b71c1c,stroke-width:2px
```

**Stage details** (in `_render_faceless`):

1. **script** (progress 8) — `_build_narration()`: template script or LLM-generated or user-provided
2. **visuals** (progress 25) — Scene image validation, card generation, scene text splitting, order application
3. **audio** (progress 48) — Voiceover WAV conversion, music mix, final audio WAV
4. **subtitles** (progress 60) — SRT generation via `speech_adapter.srt_from_script()`
5. **editing** (progress 72) — FFmpeg concat or xfade chain (transition: fade/cut/wipe)
6. **quality** (progress 90) — `video_quality.analyze_video()` + thumbnail generation

### 3.2 Text-to-Video / Image-to-Video Workflow

```mermaid
flowchart TD
    QUEUED -->|execute_job| RUNNING
    RUNNING -->|_generate_scenes| INTERMEDIATE
    INTERMEDIATE -->|_assemble_generated| SUCCEEDED
    RUNNING -->|ProviderBlocked| FAILED
    RUNNING -->|ProviderFailed| FAILED
    RUNNING -->|Exception| FAILED
    SUCCEEDED -->|approval created| PENDING
    PENDING -->|approved| APPROVED
    APPROVED -->|publish_approved| PUBLISHING
    FAILED -->|retry_job| QUEUED
    CANCELLED -->|--| CANCELLED
    
    style SUCCEEDED fill:#e3f2fd,stroke:#1976d2,stroke-width:2px
    style FAILED fill:#ffebee,stroke:#b71c1c,stroke-width:2px
```

**Stage details** (in `_generate_scenes` + `_assemble_generated`):

1. **Scene generation** (progress 10–55) — Provider.generate() per scene (ComfyUI/Replicate/Fal)
2. **Scene normalization** (progress 60) — `ffmpeg_skill.fit()` per scene to normalized resolution
3. **Assembly** (progress 75) — `ffmpeg_skill.join()` normalized scenes into joined.mp4
4. **Final render** (progress 85) — `ffmpeg_skill.render()` joined.mp4 with preset (shorts/square/youtube) → output MP4
5. **Quality** (progress 90) — `video_quality.analyze_video()` + motion detection for image-to-video
6. **Thumbnail** — `video_quality.make_thumbnail()`

## 4. Provider Adapter Pipeline

Each provider adapter (ComfyUI, Replicate, Fal, local_faceless) implements a `generate(mode, prompt, params, out_path)` method that Creator OS calls within the job lifecycle. The pipeline differs per provider:

### 4.1 local_faceless Provider

- Single `generate()` call per job (the whole video in one FFmpeg pipeline)
- No scene-by-scene provider calls
- All rendering done locally via FFmpeg

### 4.2 ComfyUI Provider

- `generate()` posts workflow to ComfyUI `/prompt` endpoint
- Polls `/history/{prompt_id}` until job completes or timeout
- Downloads output via `/view` endpoint
- One scene per `generate()` call (T2V or I2V)

### 4.3 Replicate Provider

- `generate()` posts prediction to Replicate API
- Polls prediction status until `succeeded` or timeout
- Downloads output URL

### 4.4 Fal Provider

- `generate()` posts to `queue.fal.run/{model}` 
- Polls status until `COMPLETED` or timeout
- Downloads result via `response_url`

## 5. Cost and Approval Gate

Before any cloud provider job is created, the `estimate()` function validates:

1. **Price configuration**: `REPLICATE_PRICE_PER_SECOND_USD` or `FAL_PRICE_PER_SECOND_USD` must be set
2. **Spending limit**: `VIDEO_SPENDING_LIMIT_USD` (default 0 → blocks all paid calls)
3. **Boss approval**: `approved_cost=true` must be submitted with the job create request

If any of these fail, the create_job endpoint returns HTTP 402 with a detailed error:

- `PRICE_NOT_CONFIGURED` — Configure the provider's price env var; paid generation is blocked until then
- `SPENDING_LIMIT_EXCEEDED` — Estimated cost is above the configured spending limit
- `COST_APPROVAL_REQUIRED` — Paid generation needs explicit approval; review the estimate and resubmit with `approved_cost=true`

The free local faceless workflow has `type="local"` and `price_per_second=0` — no config, no limit, no approval needed.

## 6. Job Editing and Retry

### 6.1 edit_job

Edits faceless jobs (scene order, images, voiceover, music, subtitles, transition) and re-renders:

```python
res, err = video_jobs.edit_job(db, workspace_id, job_id, changes)
```

Supported changes (from `JobEditRequest`):

| Field | Type | Effect |
|---|---|---|
| `scene_order` | `List[int]` | Reorder scenes (comma-separated indexes) |
| `scene_images` | `List[str]` | Replace scene image asset IDs |
| `scene_texts` | `List[str]` | Replace per-scene captions ( `|`-separated) |
| `script` | `str` | Replace the full script/narration |
| `prompt` | `str` | Replace the job prompt/topic |
| `voiceover_asset_id` | `str` | Replace voiceover audio asset |
| `music_asset_id` | `str` | Replace music asset |
| `subtitles` | `bool` | Enable/disable subtitle burning |
| `subtitle_chars` | `int` | Max chars per subtitle frame |
| `subtitle_font_size` | `int` | Subtitle font size |
| `subtitle_position` | `str` | Subtitle position (bottom/top/...) |
| `transition` | `str` | Transition type (fade/cut/wipe) |
| `music_volume` | `float` | Music volume factor (0.0–1.0) |

The edit re-renders from the modified inputs, preserving the original job ID.

### 6.2 retry_job

Retries failed/cancelled jobs:

```python
res, err = video_jobs.retry_job(db, workspace_id, job_id, run_now=True)
```

- Jobs in `QUEUED` status: re-queued and run if `run_now=True`
- Jobs in `FAILED` status: reset to `QUEUED`, attempt count incremented, then run
- Jobs in `RUNNING` or `SUCCEEDED`: return error ("job is running" / "job already succeeded")
- Cost gate re-evaluated on retry (same approval requirements apply)

## 7. Quality Assurance

After every render, `analyze_video()` checks:

| Check | Pass Condition |
|---|---|
| `status` | `"PASS"` or `"PASS_WITH_WARNINGS"` |
| `video_codec` | `libx264` or `copy` |
| `width`/`height` | Matches expected resolution from parameters |
| `frame_rate` | 30 fps (or configured) |
| `duration` | Matches requested duration (±0.5s tolerance) |
| `audio_stream` | Present (AAC or PCM S16LE) |
| `subtitle_segments` | SRT contains valid `-->` timestamp lines when subtitles enabled |
| `motion_detected` (image_to_video) | First and last frames not identical (warn if identical) |

If status is `FAIL`, the job is marked `FAILED` and `retry_job` can be used.

Thumbnails are generated via `make_thumbnail()` (FFmpeg seek to 8s, frame screenshot, JPEG save, 128×128 or channel‑matched resize).

## 8. Publishing Workflow

After final video approval (`approval_status = "APPROVED"`), the Publishing Agent can:

1. Generate platform-specific metadata (tags, description, title)
2. Prepare platform-specific aspect ratios (16:9 for YouTube, 9:16 for TikTok/Reels, 1:1 for Instagram Feed)
3. Upload via platform API with OAuth token
4. Record publishing status in the `publish_approved` field
5. Store analytics (views, retention) if available

The publish approval is separate from the final video approval — both must be `true` for publishing to proceed.

## 9. Recovery and Persistence

- **Job logs**: Capped at 200 entries; each entry has `at` (ISO timestamp) and `message` (≤500 chars)
- **Output checksum**: SHA-256 of the output file, stored in `output_checksum`
- **Thumbnail path**: Stored in `thumbnail_path`; generated via `make_thumbnail()`
- **Scene plan**: JSON-stored in `scene_plan`; per-scene text, duration, source reference
- **Scene outputs**: JSON-stored in `scene_outputs`; per-scene status (COMPLETED/FAILED), file path, provider_job_id, bytes
- **Recovery**: `retry_job` resets status to `QUEUED` and re-runs; cancelled jobs can be retried with incremented attempt count
- **Storage cleanup**: `shutil.rmtree(work, ignore_errors=True)` at the start of `_render_faceless` ensures fresh work directory per run

## 10. End-to-End Test Procedure

```bash
# 1. Create a faceless job
curl -X POST http://localhost:8000/api/v1/video-engine/jobs \
  -H "Authorization: Bearer <boss_token>" \
  -H "x-workspace-id: <workspace_id>" \
  -d '{
    "workflow_type": "faceless",
    "provider": "local_faceless",
    "prompt": "How to bake sourdough bread",
    "parameters": {
      "duration": 12,
      "aspect_ratio": "9:16",
      "scene_count": 4,
      "subtitles": true,
      "transition": "fade"
    },
    "approved_cost": true
  }' | jq .

# 2. Run the job
curl -X POST http://localhost:8000/api/v1/video-engine/jobs/process-queue

# 3. Poll until SUCCEEDED
while true; do
  status=$(curl -s -H "Authorization: Bearer <boss_token>" \
    http://localhost:8000/api/v1/video-engine/jobs | jq ".[0].status")
  if [ "$status" = "\"SUCCEEDED\"" ]; then break; fi
  sleep 2
done

# 4. Download output
curl -H "Authorization: Bearer <boss_token>" \
  http://localhost:8000/api/v1/video-engine/jobs/<job_id>/output > output.mp4

# 5. Verify with FFprobe
ffprobe -v error -show_entries format=duration,stream=codec_type,codec_name -of json output.mp4

# 6. Check QA report from API
curl -H "Authorization: Bearer <boss_token>" \
  http://localhost:8000/api/v1/video-engine/jobs/<job_id> | jq '.qa_report'

# 7. Approve final video
curl -X POST http://localhost:8000/api/v1/video-engine/jobs/<job_id>/approval \
  -H "Authorization: Bearer <boss_token>" \
  -d '{"action": "approve", "kind": "final"}'

# 8. Approve publishing
curl -X POST http://localhost:8000/api/v1/video-engine/jobs/<job_id>/approval \
  -H "Authorization: Bearer <boss_token>" \
  -d '{"action": "approve", "kind": "publish"}'
```

## 11. Troubleshooting Guide

| Symptom | Likely Cause | Fix |
|---|---|---|
| Job stays QUEUED | Concurrency limit (VIDEO_MAX_CONCURRENT_JOBS=1) | Increase env var or run `process-queue` manually |
| ProviderBlocked error | Cloud provider not configured (no API key / no URL / no price) | Configure env vars or switch to `local_faceless` |
| Quality check FAIL | Corrupt FFmpeg output; wrong resolution/framerate | Check `qa_report.reasons`; re-run with `retry_job`; verify FFmpeg availability |
| Subtitle burn failed | SRT generation issue or FFmpeg filter error | Check `qa_report.checks.subtitle_segments`; ensure narration has valid text |
| Output file missing | Render timeout or crash | Check job logs; increase `VIDEO_PROVIDER_TIMEOUT_SECONDS`; verify disk space |
| Audio out of sync | FFmpeg concat or mixing issue | Use `veryfast` preset; check audio asset format; re-run with `retry_job` |
| Thumbnail not generated | `make_thumbnail` failed silently | Check `qa_report.thumbnail`; ensure output file exists and is valid video |