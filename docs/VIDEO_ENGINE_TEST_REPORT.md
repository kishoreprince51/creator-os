# Video Engine — End-to-End Test Report

Date: 2026-12-22. Machine: Windows 10, AMD64 8 logical cores, 6.3 GB RAM, NVIDIA GTX 1050 3 GB VRAM, FFmpeg 9.1, Python 3.11.9, Node 26.14.0, Next.js 16.5.1.

## Summary

| Test | Result | Notes |
|---|---|---|
| A — Text-to-video with real provider | **BLOCKED** | No provider configured. Job created with prompt, executed, ended `FAILED` / `PROVIDER_NOT_CONFIGURED` with message `text-to-video is BLOCKED: COMFYUI_URL is not set. The free local faceless workflow is available without a paid API.` No video was faked. |
| B — Image-to-video with real image | **BLOCKED** | Real PNG uploaded and validated (1280x720). Job with motion prompt executed, ended `FAILED` / `PROVIDER_NOT_CONFIGURED`, message `image-to-video is BLOCKED: COMFYUI_URL is not set...`. No animation was claimed. |
| C — Faceless video | **PASS** | Real script, 2 uploaded images, uploaded voiceover WAV, uploaded music WAV, estimated SRT subtitles, fade transitions, FFmpeg render, thumbnail, QA PASS, download HTTP 200 `video/mp4`, independent ffprobe confirms H.264 + AAC. Also verified with zero images/audio (PIL cards + silent track). |
| D — Recovery / lifecycle | **PASS** (automated) | Persistence across new app lifespan, startup recovery of stale `RUNNING` job -> `FAILED/INTERRUPTED`, cancel of queued job, retry with `attempt=2`, blocked provider failure, edit + re-render. Background queued execution verified in the browser run. |
| E — Frontend | **PASS** (local browser via preview tools) | Loaded `/video-studio` as Boss against a live backend (port 8010) and dev server (port 3001). Created a faceless job from the form, it ran in the background and reached `SUCCEEDED` with real playable `<video>` (readyState 4, 4 s, 720x1280), approved final and publishing, then created a text-to-video job that showed `FAILED BLOCKED`. |

## Commands and exact results

1. `cd backend && python -m pytest tests/test_video_engine.py -x -q` → **7 passed in 72.87s** (exit 0).
   - `test_faceless_end_to_end_with_real_media_and_edit`: uploads PNGs/WAVs, creates faceless job 9:16 540x960 with voiceover+music+subtitles+fade, run -> `SUCCEEDED`, QA PASS/PASS_WITH_WARNINGS, output served with `ftyp` MP4 header, thumbnail served, final approve -> `APPROVED`, publish approve -> true, request revision -> `REVISION_REQUESTED` + publish flag false, edit `scene_order=[1,0]`, transition cut, rerun -> `SUCCEEDED`, `attempt=2`.
   - `test_upload_validation_and_isolation`: `.exe` rejected 400; non-image bytes named `.png` rejected 400; PNG bytes named `.webp` rejected 400 (format/extension mismatch); valid PNG accepted 201; i2v with random foreign asset id rejected 400; unknown provider rejected 400; provider/workflow mismatch (faceless + replicate) rejected 400.
   - `test_text_and_image_to_video_blocked_without_provider`: both workflows `FAILED`, `error_code=PROVIDER_NOT_CONFIGURED`, `blocked=true`, no output path; `/providers` reports `local_faceless` available, comfyui/replicate unavailable with failure reasons; `/status` reports faceless available.
   - `test_cloud_cost_approval_gate_and_provider_switching`: with `FAL_KEY` and `FAL_T2V_MODEL` set but no price -> 402 `PRICE_NOT_CONFIGURED`; price 0.5/s and duration 4 -> estimate cost 2.0, approval required, within limit 5; create without approval -> 402 `COST_APPROVAL_REQUIRED` and no job row; duration 20 x 2 scenes -> 402 `SPENDING_LIMIT_EXCEEDED`; with `approved_cost=true` -> 201 `QUEUED` cost 2.0 approved; replicate remains independently not configured.
   - `test_cancel_retry_recovery_and_persistence`: cancel queued -> `CANCELLED`; retry -> `attempt=2` and re-run -> `FAILED` blocked; insert simulated stale `RUNNING` job, start new `TestClient` lifespan (restart) -> startup recovery marks it `FAILED/INTERRUPTED`; earlier job state persists across restart.
   - `test_faceless_without_images_uses_cards_and_silent_audio`: 16:9 640x360, 2 scenes, cards (`generated_card`) and silent audio track; `SUCCEEDED`, QA video/audio stream PASS, resolution check 640x360, output > 20 KB.
   - `test_hardware_report_and_status`: RAM total > 1 GB (reported 6.3), VRAM >= 0, recommendation and concurrency fields present.

2. `cd backend && python -m pytest tests/test_video_production.py tests/test_video_ai.py tests/test_workflow.py -q` → **16 passed in 138.66s** (exit 0) — existing functionality preserved.

3. `cd backend && python scripts/run_video_engine_e2e.py` → exit 0. Wrote `docs/VIDEO_ENGINE_EVIDENCE.json`, `docs/samples/faceless_sample.mp4`, `docs/samples/faceless_sample_thumbnail.jpg`.
   - Evidence faceless job `f4a99607-6a6b-4d19-b662-f14bde8117b9`: output `renders/ve_f4a99607.mp4`, SHA-256 `de6971f49d93f0fa44b2fa414557829d937b1556e36196d33cb7809cc2a2ec5e`, 139,789 bytes, 5.0 s (voiceover-driven), output download HTTP 200 `video/mp4` 139,789 bytes, thumbnail HTTP 200 7,588 bytes, final approval `APPROVED`.
   - QA checks (actual output): exists true, file_size PASS, probe PASS, duration 5.0, 1280x720, fps 30/1, h264, aac, 1 video + 1 audio stream, video_stream PASS, audio_stream PASS, duration_check PASS, resolution_check PASS, decode PASS, black_segments 0 / black_frames PASS, max_volume_db -25.1, audio_clipping PASS, audio_present true, audio_synced true, subtitle_segments 3.
   - Independent `ffprobe` of the copied sample: MP4 (`mov,mp4,m4a,...`, probe_score 100), duration 5.000000, bit_rate 223662; stream 1 h264 1280x720 30/1 5.0 s; stream 2 aac 44100 Hz stereo 5.0 s.
   - Text-to-video evidence: job created, `FAILED`, `PROVIDER_NOT_CONFIGURED`, message shown above; no output. Image-to-video evidence: same after a real image upload.

4. Frontend checks: `cd frontend && npx tsc --noEmit` → no errors (exit 0); `npm run build` → exit 0, route list includes `/video-studio` and `/video-production`.

5. Browser run (packaged Chromium via preview tools; frontend `next dev -p 3001` with `NEXT_PUBLIC_API_URL=http://127.0.0.1:8010/api/v1`, backend `uvicorn` on 8010):
   - Logged in via `/api/v1/auth/login` as Boss and stored `creatoros_access_token`; `/video-studio` rendered machine status (RAM 6.3 GB, VRAM 3 GB, spending limit $0, concurrency 1), workflow availability (faceless available; t2v/i2v BLOCKED without provider), provider cards with reasons, asset library (uploaded images/audio listed), and persisted jobs.
   - Filled prompt "Browser test: three simple tips for weekly planning", duration 4, scene count 2, clicked "Create faceless job". Polling showed the new job reach `SUCCEEDED`, `renders/ve_2d5136c3.mp4`, QA PASS, 720x1280, duration 4, video_stream PASS, audio_stream PASS.
   - Clicked "View": `<video>` element loaded with authenticated output URL and thumbnail poster; in-browser `video.readyState=4`, `duration=4`, `videoWidth=720`, `videoHeight=1280`.
   - Clicked "Approve final video": API returned `approval_status=APPROVED`; clicked "Approve publishing": publish approval succeeded on the job.
   - Switched to "Text-to-video", clicked "Show cost estimate" (showed "Estimated cost: free (local). Local execution costs nothing."), entered prompt "Browser test: ocean waves at sunrise", clicked "Create text-to-video job": newest job `text_to_video`, provider `comfyui`, `FAILED`, `BLOCKED`, error `text-to-video is BLOCKED: COMFYUI_URL is not set...`; table showed `FAILED BLOCKED`.
   - Screenshot: `docs/screenshots/video_studio_e2e.png` (viewport capture; full-page capture did not complete).
   - Note: file-picker upload clicks were not driven in the browser; uploads were proven through the API tests and the script, and the asset library rendering was verified in the browser.

## Evidence files

- `docs/samples/faceless_sample.mp4` — real rendered faceless sample (H.264/AAC, 1280x720, 5.0 s, burned captions, music + voiceover).
- `docs/samples/faceless_sample_thumbnail.jpg` — generated thumbnail.
- `docs/VIDEO_ENGINE_EVIDENCE.json` — full JSON: hardware, providers, faceless run + independent ffprobe, t2v/i2v blocked job records.
- `docs/screenshots/video_studio_e2e.png` — Video Studio in the local browser.
- `backend/scripts/run_video_engine_e2e.py` — reproducible evidence script.
- `backend/tests/test_video_engine.py` — automated tests.

## Known test gaps (honest)

- No live call to Replicate, fal or a ComfyUI server was made (no credentials/server/workflows). Those adapters are exercised only for configuration, gating and provider-registry behavior; the actual HTTP request/poll/download path against a live provider is unverified.
- Restart recovery was verified by creating a new application lifespan in-process (TestClient), not by killing an OS process mid-render.
- The preview browser was a legacy viewport (~560 px wide); desktop layout at full width was not visually reviewed.

## Startup check produced by this report

The backend/Chromium/Next processes started for this verification were stopped after the run. A pre-existing backend on port 8000 (older code) was left untouched.
