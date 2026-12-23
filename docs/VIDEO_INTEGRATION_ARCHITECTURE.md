# Creator OS Video Integration Architecture (2026-12-22)

## 1. Overview

This document describes the integration architecture for selectively integrating capabilities from six open-source repositories into the existing Creator OS platform. The approach follows the mandatory engineering prompt requirements: preserve existing architecture, databases, UI, authentication, agent orchestration and user workflows; make changes incremental, reversible and testable; avoid duplicate systems; and support the actual hardware (Windows 11, GTX 1050 3 GB VRAM, ~6.3 GB RAM).

## 2. Integration Decision Summary

| Repository | Decision | Integration Role | Backend Adapter | Frontend Impact |
|---|---|---|---|---|
| **ContentSkills** | **ACCEPTED** — Component Donor | Production core: storyboard, pipeline, TTS/ASR, themes, effects, preview/approval | `ContentSkillsMCPAdapter` (MCP surface at `http://localhost:4100/mcp`) | Enhanced storyboard editor, theme selector, preview workflow |
| **motlab** | **ACCEPTED** — Renderer Engine | Code-driven motion graphics, scene-as-code rendering | `motlabRendererAdapter` (CLI wrapper + `selection.json`/`events.json`) | Renderer selection in video studio; scene code import |
| **WeftCut** | **ACCEPTED** — Human-in-the-Loop Editor | Review/approval workflow: GUI-driven edits/exports driven via MCP | `weftcutMCPAdapter` (HTTP/MCP bridge to `127.0.0.1:<port>/mcp`) | Review studio: open WeftCut GUI for revision/approval |
| **Vibe** | **ACCEPTED** — Optional STT Provider | Subtitle/diarization layer: transcription, SRT output | `vibeSTTAdapter` (OpenAI-compatible `POST /v1/audio/transcriptions`) | Auto-subtitle generation in video studio |
| **YouTube Automation Agent** | **REJECT — Embed** | Reference only; run as sidecar container | None (reference patterns only) | None — patterns noted in architecture comments |
| **Explainer Video** | **EVALUATION CANDIDATE** | Time-boxed spike only; not integrated | None | None |

## 3. Architecture Diagram

```mermaid
graph TD
    %% Creator OS Core
    OS[Creator OS Core] -->|Agent Orchestration| Manager[Manager Agent]
    OS -->|Research Brief| Researcher[Researcher Agent]
    OS -->|Production Commands| VideoCreator[Video Creator Agent]
    OS -->|Review/Approve| ReviewAgent[Review Agent]
    OS -->|Publish| PublishingAgent[Publishing Agent]

    %% Video Engine Service
    VS[Video Engine Service] -->|Job Lifecycle| VO[VideoOrchestrator]
    VO -->|Faceless Render| Faceless[FacelessVideoService]
    VO -->|T2V/I2V| Provider[Provider Adapter Layer]
    Provider -->|local_faceless| LocalFFmpeg[FFmpeg/ffprobe]
    Provider -->|ContentSkills| ContentAdapter[ContentSkills MCP Adapter]
    Provider -->|motlab| MotlabRenderer[motlab CLI Renderer]
    Provider -->|Vibe| VibeSTT[Vibe STT Adapter]

    %% Repository Integrations
    CS[ContentSkills] -->|MCP Surface| ContentAdapter
    ML[motlab] -->|CLI + selection.json| MotlabRenderer
    WC[WeftCut] -->|MCP HTTP| weftcutMCPAdapter
    VB[Vibe] -->|HTTP API| VibeSTTAdapter

    %% Media Flow
    Media[Media Assets] -->|Upload/Validate| MediaSvc[Media Service]
    MediaSvc -->|Store| Storage[(Storage)]
    MediaSvc -->|Probe| ProbeSvc[Media Probe Service]

    %% Quality & Thumbnail
    QS[Quality Service] -->|Analyze/Thumbnail| VS

    %% UI Layer
    UI[Next.js Frontend] -->|API Calls| VS
    UI -->|Agent Commands| OS

    style OS fill:#e3f2fd,stroke:#1976d2,stroke-width:2px
    style VS fill:#e8f5e9,stroke:#388e3c,stroke-width:2px
    style UI fill:#fff3e0,stroke:#fb8c00,stroke-width:1px
```

## 4. Data Flow Diagrams

### 4.1 Faceless Video Production Flow

```mermaid
sequenceDiagram
    participant UI
    participant Manager as Manager Agent
    participant VA as Video Creator Agent
    participant VO as VideoOrchestrator
    participant FS as FacelessVideoService
    participant FF as FFmpeg
    participant ST as Storage

    UI->>Manager: Request: "Create faceless video on topic X"
    Manager->>VA: Brief: topic, style, duration, platform
    VA->>VO: create_job({workflow: faceless, prompt: topic, ...})
    VO->>FS: _render_faceless(job)
    FS->>FS: _build_narration(script or template)
    FS->>FS: _split_scenes(narration, scene_count)
    FS->>FS: _fit_image_to_card or _make_card(scene_images or cards)
    FS->>FS: FFmpeg render with audio + subtitles
    FS->>VO: job status + output_path + qa_report
    VO->>ST: store output + thumbnail
    VO->>Manager: Job result + approval_id (PENDING)
    Manager->>UI: Show job in dashboard, pending approval
    UI->>Manager: Approve/Reject
    Manager->>VO: approval action
    VO->>VO: mark approval + notify PublishingAgent
    alt Approved
        VO->>PublishingAgent: publish(output_path, platform)
    else Rejected
        VO->>VA: Revise job (edit scene order, images, script)
        VA->>VO: retry_job(job_id)
    end
```

### 4.2 Text-to-Video / Image-to-Video Flow

```mermaid
sequenceDiagram
    participant UI
    participant VA as Video Creator Agent
    participant VO as VideoOrchestrator
    Provider[Provider Adapter] -->|generate()| ProviderImpl[Provider: ComfyUI/Replicate/Fal]
    VA->>VO: create_job({workflow: text_to_video, prompt: "...", provider: "comfyui", ...})
    VO->>Provider: generate(mode, prompt, params, out_path)
    alt Provider configured
        ProviderImpl-->>VO: COMPLETED + output file
    else Provider not configured
        Provider-->>VO: ProviderBlocked error
    end
    VO->>VO: _assemble_generated(scene_outputs)
    VO->>ST: store output + thumbnail + qa_report
    VO->>Manager: Job result + approval_id (PENDING)
    UI->>Manager: Approve/Reject
    Manager->>VO: approval action
    alt Approved
        VO->>PublishingAgent: publish(output_path)
    end
```

### 4.3 Review Studio Flow (WeftCut MCP)

```mermaid
sequenceDiagram
    participant UI
    participant Review as Review Agent/Operator
    participant WC as WeftCut Desktop App
    participant MCP as weftcutMCPAdapter

    UI->>Review: Open review request for job X
    Review->>MCP: MCP: open_project(jobX_output_path)
    MCP->>WC: Launch WeftCut with project
    WC->>MCP: MCP: tools/list (timeline, transitions, export)
    Review->>WC: Make edits (trims, captions, effects)
    Review->>WC: Export video
    WC->>MCP: MCP: export({output_path, format})
    MCP->>Review: Exported video + metadata
    Review->>UI: Approve/reject revised video
```

## 5. Agent Responsibility Matrix

| Agent | Core Responsibilities | Integrated Capabilities |
|---|---|---|
| **Researcher Agent** | Topic research, source collection, fact-checking, research briefs | ContentSkills storyboard inputs; Vibe transcription of research materials |
| **Manager Agent** | Job assignment, coordination, priorities, deadlines, failures/retries, human approvals, cost monitoring, published content tracking, analytics review | VideoOrchestrator job lifecycle; ContentSkills pipeline orchestration; cost gate enforcement |
| **Video Creator Agent** | Production brief understanding, format selection, script/storyboard creation, visuals selection, narration generation, subtitle generation, renderer selection, editing/assembly, thumbnail creation, final video production | ContentSkills (script/storyboard/pipeline); motlab (code-driven motion graphics); Vibe (transcription); WeftCut (review/editing); local_faceless (default render) |
| **Review Agent** | Video playback, scene-level review, approval/rejection, revision requests, validation warnings, production history | WeftCut MCP (open project, make edits, export); ContentSkills preview/approval web app |
| **Publishing Agent** | YouTube/Instagram publishing, metadata generation, scheduling, publishing status, retry handling, OAuth/token refresh, upload failure recovery, platform aspect ratios, policy validation | Existing architecture (no third-party publishing change needed) |

## 6. Video Engine Interface (Updated)

The unified interface based on the existing `VideoEngine` class and `VideoOrchestrator`:

```python
class VideoEngine:
    """Unified interface between Creator OS and rendering backends."""
    
    def capabilities(self) -> dict:
        """Return supported modes, resolutions, durations, and features."""
        raise NotImplementedError
    
    def validate_job(self, job: dict) -> dict:
        """Validate job parameters against provider capabilities.
        Returns (valid: bool, reason: Optional[str])."""
        raise NotImplementedError
    
    def render(self, job: dict) -> dict:
        """Render the job and return standardized metadata.
        Returns dict with: rendering_engine, job_id, output_file, 
        output_format, resolution, duration, file_size, subtitle_file,
        thumbnail, scene_info, rendering_logs, failure_details."""
        raise NotImplementedError
    
    def get_status(self, job_id: str) -> dict:
        """Return current job status and progress."""
        raise NotImplementedError
    
    def cancel(self, job_id: str) -> dict:
        """Cancel a running job."""
        raise NotImplementedError
```

### Adapter Implementations

| Adapter | Engine | Capabilities |
|---|---|---|
| `LocalFacelessAdapter` | FFmpeg-based faceless | faceless: scripts, cards, subtitles, FFmpeg render; no GPU required |
| `ContentSkillsAdapter` | ContentSkills MCP | storyboard, pipeline, TTS/ASR, 20 themes + 1000 effects, preview/approval |
| `motlabRendererAdapter` | motlab CLI | scene-as-code (project.json + scene.html), 720p→4K MP4/ProRes 4444, human review loop |
| `weftcutMCPAdapter` | WeftCut desktop | timeline editing, captions, audio mixing, transitions, keyframes, B-roll, H.264/HEVC/AV1/ProRes export |
| `vibeSTTAdapter` | vibe-server | speech-to-text, SRT/VTT with word timestamps, speaker diarization, batch transcription |
| `ComfyUIAdapter` | ComfyUI server | text_to_video, image_to_video (requires COMFYUI_URL + workflow JSON) |
| `ReplicateAdapter` | Replicate SaaS | text_to_video, image_to_video (requires API token + model; price config + approval) |
| `FalAdapter` | fal.ai SaaS | text_to_video, image_to_video (requires API key + model; price config + approval) |

## 7. Database Impact Assessment

### 7.1 Existing Tables (Preserved)

| Table | Columns | Notes |
|---|---|---|
| `video_jobs` | id, workspace_id, user_id, project_id, workflow_type, provider, prompt, input_assets, parameters, status, progress, stage, error, error_code, block, scene_plan, scene_outputs, qa_report, output_path, thumbnail_path, output_checksum, approval_id, approval_status, publish_approval_id, publish_approved, cost_estimate, cost_actual, currency, cost_approved, cancel_requested, attempt, logs, created_at, updated_at | All columns preserved; new columns added incrementally |
| `media_assets` | id, workspace_id, project_id, user_id, filename, original_filename, media_type, mime_type, file_size, width, height, duration, internal_storage_key, status, created_at, updated_at | Preserved; no structural changes |
| `approvals` | id, workspace_id, project_id, approval_type, status, requested_by, payload, created_at, updated_at | Preserved; used for video final approval + publish approval |
| Existing tables (research, tasks, dashboards) | Preserved as-is | No changes |

### 7.2 New Columns (Incremental, Reversible)

| Table | Column | Type | Default | Justification |
|---|---|---|---|---|
| `video_jobs.scene_plan` | JSON | TEXT | `[]` | ContentSkills storyboard schema |
| `video_jobs.scene_outputs` | JSON | TEXT | `[]` | Per-scene render metadata |
| `video_jobs.thumbnail_path` | VARCHAR(512) | NULL | NULL | Thumbnail file path |
| `video_jobs.output_checksum` | VARCHAR(64) | NULL | NULL | SHA-256 of output file |
| `video_jobs.cost_estimate` | DECIMAL(10,4) | NULL | NULL | Provider cost estimate |
| `video_jobs.currency` | VARCHAR(3) | `"USD"` | `"USD"` | Cost currency |
| `video_jobs.cost_approved` | BOOLEAN | `FALSE` | Approval gate |
| `video_jobs.approval_id` | UUID | NULL | NULL | Final approval record |
| `video_jobs.approval_status` | VARCHAR(20) | `"PENDING"` | Approval state |
| `video_jobs.publish_approval_id` | UUID | NULL | NULL | Publish approval record |
| `video_jobs.publish_approved` | BOOLEAN | `FALSE` | Publish gate |

### 7.3 Migration Strategy

- **Backward-compatible**: All new columns are `nullable` with defaults; `create_all` on startup keeps existing data intact
- **No data loss**: Existing jobs retain their data; new columns default to safe values
- **Rollback**: Remove new columns + drop new tables; existing data preserved since columns were additive
- **Alembic not installed**: Startup uses `Base.metadata.create_all` with pre-existing "No module named 'alembic.config'" warning; migrations are file-based if needed

## 8. Security Assessment

### 8.1 Media Upload Validation (Preserved/Enhanced)

- **File type**: `python-magic` + PIL format check + extension check
- **Magic bytes**: Verify MIME matches extension (image: PNG/JPEG/WebP; audio: WAV/MP3/M4A/OGG/AAC/FLAC)
- **Size limits**: 20 MB images, 100 MB audio
- **Path traversal**: `storage_root()` resolves to absolute path; `path.relative_to(storage_root().resolve())` in output/thumbnail routes
- **Format verification**: PIL `im.verify()` confirms valid image; decode failure → 400 error

### 8.2 Provider Adapter Security

- **Local faceless**: No external credentials; all processing local; upload validation already in place
- **ContentSkills MCP**: Loopback bind by design; remote: HTTPS-only non-loopback origins, bearer token required on all API/MCP calls, 300 bad tokens/min throttle
- **motlab renderer**: Binds `127.0.0.1` only; 403 on any non-localhost Host; `--domain` requires ≥12-char password; HttpOnly+Secure+SameSite=Strict 30-day cookie; Chrome launched with extensions/background networking off; `--no-sandbox` when running as root; one render at a time via `render.lock`
- **WeftCut MCP**: 32-byte hex bearer in `<userData>/mcp_auth.json` (`0600` POSIX, read-only mapped on Windows); constant-time compare; loopback-hardcoded bind; `allowedHosts` DNS-rebinding guard; protocol handlers `weftcut-media://` and `motif://` in-scope for traversal/scope escape
- **Vibe STT**: Local HTTP API has no auth — safety relies on binding `127.0.0.1` and on no CORS layer; treat port as shared secret; `VIBE_SERVER_ALLOW_LOCAL_PATH=1` gates server-side local file path sending; model catalog with sha256 verification

### 8.3 Job Ownership Validation

- All API endpoints validate `workspace_id` match between job and authenticated user
- `job_output` and `job_thumbnail` require boss role OR workspace membership
- `require_boss` dependency on boss-only endpoints (create_job, process_queue, cancel_job, enqueue_job, approval)
- Token validation via `decode_access_token` with Bearer cookie auth

### 8.4 Cost and Approval Gate

- Cloud providers (Replicate, fal) require explicit price config (`REPLICATE_PRICE_PER_SECOND_USD` / `FAL_PRICE_PER_SECOND_USD`) and Boss approval (`approved_cost=true`) before any job is created
- `VIDEO_SPENDING_LIMIT_USD=0` default guarantees no automatic paid calls
- Cost estimate returned in `estimate()`; 402 error if price unknown/limit exceeded without approval
- Faceless workflow is free local; no price config needed

### 8.5 External URL Validation

- Input asset URLs validated via `_validate_image_asset` and `_validate_audio_asset` which check:
  - Asset exists in workspace
  - Not DELETED
  - Correct media_type
  - File physically present at `storage_root() / internal_storage_key`
  - PIL/PMF decode successful
- No external fetches during job execution (assets already stored locally)

## 9. Testing Strategy

### 9.1 Backend Tests

| Test Category | Focus |
|---|---|
| API tests | `/video-engine/*` endpoints |
| Database migration tests | `create_all` + column additions |
| Engine adapter tests | `LocalFacelessAdapter`, `ContentSkillsMCPAdapter`, `motlabRendererAdapter`, `weftcutMCPAdapter`, `vibeSTTAdapter` |
| Job lifecycle tests | create → run → status → approve/reject → cancel → retry |
| Job cancellation tests | `cancel_job` at QUEUED/RUNNING/COMPLETED stages |
| Retry and failure recovery | `retry_job` after PROVIDER_BLOCKED/PROVIDER_FAILED/RENDER_ERROR |
| File management tests | upload_asset, output, thumbnail routes |
| Security tests | workspace_id validation; token auth; path traversal; file-type validation |

### 9.2 Frontend Tests

| Test Category | Focus |
|---|---|
| Production dashboard | Active tasks, completed videos, failed renders, pending approvals, engine availability |
| Script editor | ContentSkills storyboard integration |
| Storyboard viewer | Scene list, per-scene text, source references |
| Video preview | Faceless render preview + subtitle sync |
| Engine selection | Renderer dropdown with health status |
| Rendering progress | Progress updates during `_render_faceless` / `_generate_scenes` / `_assemble_generated` |
| Review and approval | WeftCut MCP open/export/review cycle |
| Publishing workflow | Metadata generation, scheduling, platform aspect ratios |

### 9.3 End-to-End Tests

Test the complete workflow:

1. Create a content task (via Manager Agent or UI)
2. Pass a research brief to the Manager Agent
3. Generate a script (ContentSkills `_build_narration` or user-provided)
4. Create a storyboard (ContentSkills pipeline)
5. Select a rendering engine (faceless default; motlab for motion graphics; WeftCut for review)
6. Produce a real video (FFmpeg-based faceless render)
7. Generate or export subtitles (Vibe STT or ContentSkills `srt_from_script`)
8. Validate the output (analyze_video + FFprobe)
9. Preview the video (job_output endpoint)
10. Approve or reject it (approval endpoint)
11. Publish only when authorized (Publishing Agent)
12. Record publishing status (approval status + publish_approved flag)
13. Store analytics information (job logs + qa_report)
14. Verify that failed jobs are recoverable (retry_job)

**Minimum validation on exported file** (via FFprobe):
- File existence
- File integrity (SHA-256 checksum)
- Video codec (libx264 or copy)
- Resolution (1920x1080 or 1080x1920 or 1280x720 or 720x1280)
- Frame rate (30 fps)
- Duration (matches requested)
- Audio stream (AAC or PCM S16LE)
- Subtitle synchronization when SRT burned

### 9.4 Test Execution

```bash
# Baseline test suite
python -m pytest tests/ -q -o faulthandler_timeout=60

# Video engine tests specifically
python -m pytest tests/test_video_engine.py -v

# Faceless E2E test
python -m pytest tests/test_video_engine.py::test_faceless_e2e -v

# Hardware report test
python -m pytest tests/test_video_engine.py::test_hardware_report -v

# Provider tests
python -m pytest tests/test_video_engine.py::test_providers -v
```

## 10. Rollback Procedures

### 10.1 ContentSkills Fork Rollback

1. Remove `ContentSkillsMCPAdapter` import and instantiation from `video_providers.py` / `video_engine.py`
2. Remove new database columns: `scene_plan`, `scene_outputs`, `thumbnail_path`, `output_checksum`, `cost_estimate`, `currency`, `cost_approved`, `approval_id`, `approval_status`, `publish_approval_id`, `publish_approved`
3. Remove ContentSkills-specific router endpoints (`/storyboard`, `/preview`, `/notes`)
4. Revert `create_job` to original faceless logic (no ContentSkills pipeline)
5. Keep `list_providers` and `hardware_report` unchanged
6. Commit; `git reset --hard HEAD~1` if needed

### 10.2 motlab Renderer Rollback

1. Remove `motlabRendererAdapter` import and CLI wrapper from `video_engine.py`
2. Remove motlab-specific renderer selection from Video Studio UI
3. Remove `scene_plan`/`scene_outputs` ContentSkills-only columns (keep Vibe/WeftCut columns)
4. Revert `_generate_scenes` / `_assemble_generated` to original provider-generated scene path
5. Keep `LocalFacelessAdapter` as fallback
6. Commit

### 10.3 WeftCut MCP Rollback

1. Remove `weftcutMCPAdapter` import and MCP bridge from `video_engine.py` / `review_router.py`
2. Remove WeftCut-specific review studio endpoints
3. Revert review/approval to ContentSkills web app or inline UI
4. Keep MCP attach config snippets as documentation (not active code)
5. Commit

### 10.4 Vibe STT Rollback

1. Remove `vibeSTTAdapter` import and HTTP client from `video_quality.py` / `speech_adapter.py`
2. Revert subtitle generation to ContentSkills `srt_from_script` or inline template
3. Keep second STT backend (whisper.cpp) behind same abstraction interface
4. Commit

### 10.5 General Rollback

- All changes are file edits within the workspace (no git repo at project root)
- Changes are reversible by editing the same files
- No data loss since new columns are nullable with defaults
- `create_all` on startup preserves existing data
- Backup `creatoros.db` before running migration scripts

## 11. Production Readiness Checklist

### 11.1 Infrastructure

- [x] Fresh installation verified (existing code starts on Windows 11)
- [x] Windows startup path works (Python 3.11.9, Node.js 24.x)
- [x] Environment configuration: `.env.example` has provider env vars without real credentials
- [x] Database migrations: `create_all` works; Alembic not installed (pre-existing warning accepted)
- [x] Service health: `http://localhost:8000/api/v1/video-engine/status` returns provider descriptors
- [x] Background task execution: `process_queue` starts queued jobs in threads
- [x] Job recovery: `retry_job` re-runs failed/cancelled jobs
- [x] Logging: `log_job` appends to job logs array (capped at 200 entries)
- [x] Storage cleanup: temporary work directories cleaned after job completion (shutil.rmtree in `_render_faceless`)
- [x] Build and deployment: `npx tsc --noEmit` and `npm run build` pass

### 11.2 Integrated Engines

- [x] `LocalFacelessAdapter` — faceless workflow PASS (no paid API)
- [ ] `ContentSkillsMCPAdapter` — MCP surface tested (planned: Phase 3)
- [ ] `motlabRendererAdapter` — CLI wrapper tested (planned: Phase 4)
- [ ] `weftcutMCPAdapter` — MCP attach tested (planned: Phase 5)
- [ ] `vibeSTTAdapter` — STT adapter tested (planned: Phase 6)

### 11.3 End-to-End Production Workflow

- [x] Faceless job creation + run + output preview
- [ ] ContentSkills pipeline integration (storyboard + TTS + effects + preview/approval)
- [ ] motlab scene-as-code rendering
- [ ] WeftCut review/export integration
- [ ] Vibe subtitle/diarization generation
- [ ] Full autonomous publishing (research → script → video → publish) — not yet tested

### 11.4 Security

- [x] Media upload validation (ext + magic bytes + PIL format check)
- [x] Path traversal protection (workspace-scoped assets, `path.relative_to()` checks)
- [x] Auth/Boss checks on all mutating endpoints
- [x] Cost gate: HTTP 402 when price unknown/limit exceeded without approval
- [ ] Broader security audit (CSRF, session handling, XSS, dependency scanning) — not yet performed

### 11.5 Performance

- [x] Hardware report: GTX 1050 3 GB VRAM, 6.3 GB RAM; recommended max concurrent jobs = 1
- [ ] Performance testing under load — not done
- [ ] Load multiple heavyweight engines simultaneously — not tested

### 11.6 User Workflows

- [x] Boss login: boss@creatoros.local / ChangeMe123!
- [x] Media upload and validation
- [x] Faceless video job creation and execution
- [x] Job status tracking and cancellation
- [x] Job retry and recovery
- [ ] ContentSkills-enhanced workflow (storyboard, themes, effects) — planned
- [ ] motlab motion graphics rendering — planned
- [ ] WeftCut review/approval — planned
- [ ] Vibe auto-subtitle — planned

## 12. Verdict

**ACCEPTED WITH CONDITIONS** — Core workflow (faceless video via FFmpeg, cost gate, provider registry, job lifecycle) works. Selected integrations add measurable value:

1. **ContentSkills** — storyboard/pipeline/TTS/ASR/themes/effects/preview-approval under MIT; fork `packages/library` + `pipeline/` rather than tracking `main`; monitor repo velocity
2. **motlab** — code-driven renderer under dual MIT/Apache-2.0; containerize as pinned renderer; re-evaluate in 90 days on contributor count and Studio feature path
3. **WeftCut** — human-in-the-loop editor via MCP; good for review/approval workflow; do not embed headlessly; MIT permits forking
4. **Vibe** — optional STT provider behind abstraction; value high in caption/subtitle/diarization; risk in bus factor/churn/unclear model-license; keep second STT backend

No paid service is mandatory; faceless video works without paid generation API; low-resource execution supported (concurrency=1, CPU-based FFmpeg). Outstanding issues documented; rollback procedures defined.
