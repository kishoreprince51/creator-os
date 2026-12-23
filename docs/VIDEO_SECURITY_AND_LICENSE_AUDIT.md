# Creator OS Video Security and License Audit (2026-12-22)

## 1. License Audit Summary

| Repository | License | Commercial Use | Redistribution | Key Obligations |
|---|---|---|---|---|
| **ContentSkills** | MIT (Copyright 2026 Blotato) | ✅ Allowed | ✅ Allowed | Preserve copyright notice; fonts/models have separate licences |
| **YouTube Automation Agent** | MIT (Copyright 2025 YouTube Automation Agent Contributors) | ✅ Allowed | ✅ Allowed | Preserve copyright notice; no warranty |
| **motlab** | MIT OR Apache-2.0 | ✅ Allowed (both) | ✅ Allowed | MIT: preserve copyright; Apache-2.0: preserve copyright, patent grant, NOTICE file |
| **WeftCut** | MIT (Copyright 2026 UncleChair) | ✅ Allowed | ✅ Allowed | Preserve copyright notice; ffmpeg (GPLv3) and LGPL-2.1 shared libs are bundled as sidecars (subprocess only, no linking) |
| **Explainer Video** | MIT (Copyright 2026 doorlessai) | ✅ Allowed | ✅ Allowed | Preserve copyright notice; no warranty |
| **Vibe** | MIT (Copyright 2024 thewh1teagle) | ✅ Allowed (code) | ✅ Allowed (code) | Preserve copyright notice; **model weights NOT covered by MIT grant** (Parakeet/Nemotron from NVIDIA) |

### 1.1 Third-Party Dependency Licenses (Runtime)

| Dependency | License | Usage | Notes |
|---|---|---|---|
| **FFmpeg** | LGPL/GPL (depending on build) | Video transcoding, mixing, subtitles | Default builds use GPL; some features (libx264, libx265) are GPL-only |
| **PIL/Pillow** | HPND (historical) + MIT-ish | Image processing, card generation | Permissive; no commercial restriction |
| **mediabunny** (motlab) | MPL-2.0 | Web-based video encoding | MPL-2.0 requires source disclosure for modifications; safe for linking |
| **p5.js** (motlab runtime) | LGPL-2.1 | Canvas drawing library | Loaded at runtime, not vendored; LGPL requires source disclosure |
| **GSAP** (motlab runtime) | Webflow license | Animation library | Loaded at runtime; has own commercial-use terms; review before shipping |
| **three.js** (motlab runtime) | MIT | 3D rendering | Permissive |
| **Kokoro TTS** (ContentSkills) | Apache-2.0 | Local text-to-speech | Permissive |
| **Whisper** (ContentSkills) | MIT | Speech-to-text | Permissive |
| **edge-tts** (Explainer Video) | MIT | TTS via Microsoft Edge | Calls unofficial Microsoft endpoint; service terms may apply |
| **whisper.cpp** (Vibe) | MIT | STT inference | Permissive |
| **ggml** (Vibe) | MIT | Tensor computation | Permissive |
| **Parakeet/Nemotron weights** (Vibe) | NVIDIA proprietary | STT model weights | **NOT covered by MIT grant**; commercial use requires NVIDIA license review |

### 1.2 License Compliance Actions Required

1. **Preserve attribution**: All integrated code must include original copyright notices
2. **motlab runtime dependencies**: Review GSAP Webflow license and p5.js LGPL-2.1 before shipping to end users (both loaded at runtime, not vendored)
3. **Vibe model weights**: Verify NVIDIA Parakeet/Nemotron weight licensing before commercial Creator OS use
4. **ContentSkills fonts/models**: Verify third-party font/model licenses before commercial whitelabelling
5. **WeftCut ffmpeg**: GPL-3.0 ffmpeg sidecar (subprocess only) — redistribution obligations pass to anyone redistributing installers
6. **Explainer Video styles**: Styles are "inspired by" named YouTube channels (Vox, Kurzgesagt, 3Blue1Brown, LEMMiNO) — MIT covers code, not trade-dress/brand risk at scale

## 2. Security Audit

### 2.1 Media Upload Validation

| Check | Status | Implementation |
|---|---|---|
| File extension validation | ✅ PASS | `IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}`; `AUDIO_EXTS = {".wav", ".mp3", ".m4a", ".ogg", ".aac", ".flac"}` |
| Magic bytes / MIME type | ✅ PASS | `python-magic` + PIL format check (`im.verify()`) + PIL decode attempt; extension must match PIL-detected format |
| File size limits | ✅ PASS | 20 MB images, 100 MB audio (`MAX_IMAGE_BYTES`, `MAX_AUDIO_BYTES`) |
| Image decode validation | ✅ PASS | `Image.open()` + `im.verify()` + dimensions extraction; rejects non-decodable files |
| Path traversal protection | ✅ PASS | `storage_root()` resolves to absolute path; `path.relative_to(storage_root().resolve())` in output/thumbnail routes; `path.resolve()` for all file operations |
| Workspace scoping | ✅ PASS | All `MediaAsset` queries filter by `workspace_id` |
| User ownership | ✅ PASS | `create_asset` stores `user_id`; `job_output` checks `user.is_superuser or workspace in user.workspaces` |

### 2.2 API Security

| Check | Status | Implementation |
|---|---|---|
| Authentication | ✅ PASS | `require_boss` dependency on mutating endpoints; `decode_access_token` for token validation |
| Authorization (Boss only) | ✅ PASS | All job creation, enqueue, cancel, retry, edit, approval endpoints require Boss role |
| Workspace isolation | ✅ PASS | `get_workspace_id` dependency; all DB queries filter by `workspace_id` |
| CSRF protection | ⚠️ PARTIAL | Token-based auth (Bearer/cookie); no explicit CSRF token; cookie auth may be vulnerable to CSRF if SameSite not set |
| Session handling | ⚠️ PARTIAL | Token stored in localStorage/cookie; cookie-based auth should set `SameSite=Strict` |
| XSS protection | ⚠️ PARTIAL | Frontend renders user content as text; no explicit XSS sanitization in backend |
| Rate limiting | ⚠️ PARTIAL | ContentSkills MCP has 300 bad tokens/min throttle; Creator OS has no global rate limiting |
| Input validation | ✅ PASS | Pydantic models for request bodies; path traversal protection on file operations |

### 2.3 Provider Adapter Security

| Provider | Security Concern | Mitigation |
|---|---|---|
| **local_faceless** | FFmpeg command injection via file paths | All file paths are validated via `storage_root()` + `path.resolve()`; FFmpeg args are constructed from validated paths; no user-supplied strings in shell commands |
| **ContentSkills** | Agent-executed install: prompt injection via third-party themes/templates | Installer is prose an LLM agent follows; supply-chain vector; mitigated by using only trusted themes/templates from the MIT-licensed codebase; no external theme installation without review |
| **motlab** | LLM-authored HTML/JS executes in Chrome | Scene pages are "trusted code, like any script you run"; mitigated by running in disposable container/VPS; `--no-sandbox` only when running as root; one render at a time via `render.lock`; Chrome launched with extensions/component updates/background networking off |
| **WeftCut** | MCP token plaintext on disk | 32-byte hex bearer in `<userData>/mcp_auth.json` (`0600` POSIX, read-only mapped on Windows); any local process reading it can drive the editor; mitigated by loopback-only bind + DNS-rebinding guard; Motifs are user-authored web content executed by app |
| **Vibe** | Unauthenticated local HTTP API | No auth middleware; safety relies on binding `127.0.0.1` and no CORS layer; `VIBE_SERVER_ALLOW_LOCAL_PATH=1` gates server-side local file path sending; model catalog with sha256 verification |
| **ComfyUI** | Workflow JSON injection via user-supplied prompt | `{{PROMPT}}` and `{{IMAGE}}` placeholders replaced via `json.dumps()` + `json.loads()`; no direct string interpolation into JSON |
| **Replicate** | User-supplied API token + model ID | Token stored in env var (not hardcoded); `REPLICATE_INPUT_JSON` extra params validated via `json.loads()`; billing blocked without `approved_cost=true` |
| **Fal** | User-supplied API key + model ID | Key stored in env var (not hardcoded); all parameters validated via Pydantic |

### 2.4 Secret Management

| Secret | Storage | Redaction | Notes |
|---|---|---|---|
| `REPLICATE_API_TOKEN` | Env var (not committed) | Redacted in logs | `os.environ.get()`; never logged in full |
| `FAL_KEY` | Env var (not committed) | Redacted in logs | `os.environ.get()`; never logged in full |
| `COMFYUI_API_KEY` | Env var (not committed) | Redacted in logs | `os.environ.get()`; never logged in full |
| `VIDEO_SPENDING_LIMIT_USD` | Env var (default 0) | Not sensitive | Controls cost gate |
| Boss password hash | Database (hashed) | Not exposed | `ChangeMe123!` default; should be changed in production |
| JWT access token | localStorage/cookie | Not exposed | `decode_access_token()` validates on each request |

### 2.5 Path Traversal Protection

| Route | Protection |
|---|---|
| `job_output` | `path = (storage_root() / job.output_path).resolve()` → `path.relative_to(storage_root().resolve())` → 404 if outside |
| `job_thumbnail` | Same pattern as `job_output` |
| `media_storage` | All file operations use `storage_root().resolve()` as base; `path.relative_to()` check |
| Upload validation | File bytes read into memory; `create_asset` validates and stores with generated internal path; no user-supplied path accepted |

### 2.6 Cost Gate Security

| Check | Status | Implementation |
|---|---|---|
| Cloud price unknown → HTTP 402 | ✅ PASS | `PRICE_NOT_CONFIGURED` error when `est.get("known")` is False |
| Spending limit exceeded → HTTP 402 | ✅ PASS | `SPENDING_LIMIT_EXCEEDED` error when `est.get("within_spending_limit")` is False |
| Approval required → HTTP 402 | ✅ PASS | `COST_APPROVAL_REQUIRED` error when `approved_cost` is False for cloud providers |
| Free local provider (no config) | ✅ PASS | `local_faceless` has `type="local"`, `price_per_second=0`; no gate applies |
| `VIDEO_SPENDING_LIMIT_USD=0` default | ✅ PASS | Guarantees no automatic paid calls; any paid estimate exceeds 0 and is blocked |

### 2.7 Resource Limits

| Resource | Limit | Enforcement |
|---|---|---|
| Image upload size | 20 MB | `MAX_IMAGE_BYTES` check + HTTP 413 |
| Audio upload size | 100 MB | `MAX_AUDIO_BYTES` check + HTTP 413 |
| Concurrent jobs | `VIDEO_MAX_CONCURRENT_JOBS` (default 1) | `len(_ACTIVE_JOBS) >= max_conc` → 429 + job stays queued |
| Job duration | 1–600 seconds | `duration <= 0 or duration > 600` → 400 |
| Scene count (faceless) | 1–12 | `scene_count < 1 or scene_count > 12` → 400 |
| Scene count (T2V/I2V) | 1–6 | `scene_count < 1 or scene_count > 6` → 400 |
| Job logs | 200 entries max | `logs[-200:]` cap |
| FFmpeg timeout | 300s (configurable) | `subprocess.run(timeout=...)` → TimeoutExpired → kill |

### 2.8 External URL Validation

| Input | Validation |
|---|---|
| Image asset upload | PIL `im.verify()` + format check + dimensions |
| Audio asset upload | File extension + media_type check via `create_asset` |
| Image asset reference in job | `_validate_image_asset()` — exists in workspace, not deleted, correct media_type, file on disk, PIL decodes |
| Audio asset reference in job | `_validate_audio_asset()` — exists in workspace, not deleted, correct media_type, file on disk |

No external URLs are fetched during job execution. All assets are validated at upload time and at job creation time.

## 3. Security Gaps and Recommendations

### 3.1 Outstanding Security Items

| Item | Severity | Description | Recommendation |
|---|---|---|---|
| CSRF protection | Medium | No explicit CSRF token; cookie-based auth vulnerable to CSRF | Add `SameSite=Strict` to auth cookies; add CSRF token for state-changing requests |
| Rate limiting | Medium | No global rate limiting on API endpoints | Add rate limiting middleware (e.g., slowapi) to prevent abuse |
| XSS sanitization | Low | No explicit XSS sanitization in backend | Add input sanitization; frontend should use textContent over innerHTML |
| Dependency scanning | Medium | No automated dependency vulnerability scanning | Add `pip-audit` and `npm audit` to CI pipeline |
| Broader security audit | Medium | Only video engine upload route audited; broader audit not performed | Perform full audit: CSRF, session handling, XSS, dependency scanning, injection points |
| ContentSkills prompt injection | Medium | Agent-executed install follows prose instructions | Use only trusted themes/templates; review any third-party theme installation |
| motlab code execution | High | LLM-authored HTML/JS executes in Chrome | Run in disposable container; no secrets in project folder; pre-warm model downloads |
| WeftCut plaintext token | Medium | MCP bearer token in plaintext on disk | Acceptable for local loopback use; document that token should not be shared |
| Vibe unauthenticated API | Medium | No auth middleware on local HTTP API | Bind to 127.0.0.1 only; treat port as shared secret; no CORS layer |
| Vibe model weights | Medium | NVIDIA Parakeet/Nemotron weights not covered by MIT grant | Verify licensing before commercial use; document in license audit |
| Explainer Video edge-tts | Low | Calls unofficial Microsoft Edge TTS endpoint | Document as dependency; provide fallback TTS (edge-tts or local TTS) |
| Explainer Video brand risk | Low | Styles "inspired by" named YouTube channels | Document trade-dress risk; consider renaming styles before commercial use |

### 3.2 Security Checklist (Definition of Done)

- [x] Media upload validation (ext + magic bytes + PIL format check)
- [x] Path traversal protection (workspace-scoped assets, `path.relative_to()` checks)
- [x] Auth/Boss checks on all mutating endpoints
- [x] Cost gate: HTTP 402 when price unknown/limit exceeded without approval
- [x] Job ownership validation (workspace_id match)
- [x] Provider adapter security (command injection, workflow injection, API key storage)
- [ ] CSRF protection (SameSite=Strict + token)
- [ ] Rate limiting middleware
- [ ] XSS input sanitization
- [ ] Dependency vulnerability scanning (pip-audit + npm audit)
- [ ] Broader security audit (all routes, not just video engine)
- [ ] Production security review (HTTPS, reverse proxy, certificate management)

## 4. Compliance Summary

### 4.1 Data Privacy

- All data stored locally (SQLite, local file storage)
- No telemetry by default (ContentSkills PostHog only for hosted deployments; Vibe Aptabase is opt-in)
- No client footage sent to external services unless explicitly configured (cloud providers require API keys)
- Faceless workflow is fully local; no external calls

### 4.2 Content Rights

- Uploaded media: User is responsible for rights to uploaded assets
- Generated content: Faceless video uses user-provided or template-generated content; no third-party copyrighted material
- Stock music/audio: If using ContentSkills 29 SFX, verify license terms before commercial use
- Vibe model weights: NVIDIA licensing review required before commercial use

### 4.3 Platform Policy

- YouTube/Instagram/TikTok publishing: Requires valid platform credentials; user must comply with platform terms of service
- Copyright checks: Platform policy validation should be performed before publishing (not yet implemented)
- Human approval required before public publishing by default (existing Approval system)

## 5. Rollback Procedures (Security-Related)

### 5.1 If a Security Vulnerability is Found

1. **Immediate**: Disable the affected adapter (remove from `PROVIDERS` dict and `ADAPTER_REGISTRY`)
2. **Short-term**: Block the affected endpoint via middleware or router removal
3. **Medium-term**: Patch the vulnerability in the adapter code
4. **Long-term**: Re-enable after security review and test verification

### 5.2 If a License Issue is Found

1. **Immediate**: Remove the affected code from the codebase
2. **Short-term**: Replace with a clean-room implementation or alternative library
3. **Medium-term**: Update attribution notices and license files
4. **Long-term**: Re-integrate with proper licensing verification

### 5.3 If a Dependency is Compromised

1. **Immediate**: Pin to last known-good version; block installation
2. **Short-term**: Switch to alternative dependency or implement in-house
3. **Medium-term**: Audit the dependency's source code
4. **Long-term**: Re-integrate with verified dependency and automated scanning