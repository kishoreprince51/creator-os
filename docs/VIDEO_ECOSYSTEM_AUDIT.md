# Creator OS Video Ecosystem Audit — Baseline Report (2026-12-22)

## 1. Repository Baseline

### 1.1 Existing Creator OS Repository Structure

| Category | Details |
|---|---|
| **Primary OS** | Windows 11 |
| **Hardware** | AMD Ryzen 5 3550H, ~6 GB RAM, NVIDIA GTX 1050 3 GB VRAM |
| **Python** | 3.11.9 |
| **Node.js** | 24.x |
| **Backend** | FastAPI on localhost:8000 |
| **Frontend** | Next.js on localhost:3000 |
| **Agents** | Researcher Agent, Video Creator Agent, Manager Agent, Boss Dashboard |
| **Capabilities** | Research, video production workflows, tasks, dashboards, agent orchestration |
| **Video Capabilities** | Existing adapters: ComfyUI, Replicate, fal, local_faceless; FFmpeg/ffprobe integration; media_service (validation, storage); video_quality (analyze_video, make_thumbnail); speech_adapter (srt_from_script, write_srt); ffmpeg_skill_adapter (probe/fit/join/caption/render) |
| **Database** | SQLAlchemy models, SQLite for tests, create_all on startup, Alembic not installed (pre-existing warning) |
| **Authentication** | Boss login boss@creatoros.local / ChangeMe123!, token in localStorage/cookie |
| **Existing Tests** | 85 pytest tests collected; test_video_engine.py (7 tests, faceless E2E), test_autonomous.py (7 tests), test_publishing.py, test_workflow.py |
| **Docs** | docs/AUTONOMOUS_PRODUCTION.md, docs/FRONTEND_TRANSFORMATION.md, docs/PHASE_14_ACCOUNT_SETUP_GUIDE.md, docs/samples/, docs/screenshots/ |

### 1.2 Known Constraints

- Budget: ₹0 for mandatory services, hosting, APIs and storage
- No paid APIs mandatory — faceless video must work without paid generation API
- GTX 1050 3 GB VRAM limits local generative video models (typically 8–24 GB+ VRAM)
- 6.3 GB system RAM; keep concurrency at 1 for FFmpeg renders
- Faceless workflow is free local; t2v/i2v blocked without provider credentials

## 2. Repository Research Results

### 2.1 ContentSkills (blotato/contentskills)

| Dimension | Finding |
|---|---|
| **What it is** | "Content Skills for AI Agents" — local, agent-driven short-form vertical video studio. AI agent writes storyboard, user reviews/approves in local web app, local pipeline renders video. |
| **License** | MIT (Copyright 2026 Blotato); permits whitelabelling; fonts/models have separate licences |
| **Languages / stack** | JS/TS monorepo (turbo, Node >=22, TypeScript ^7, Vitest ^5); Python components via uv; 13 packages: api, api-schema, db, engine, library, local, mcp-server, preview, queue, shared, storage, web, worker-render |
| **Entry points** | `npm run setup` → `npm start` (single process: API + MCP + preview + render worker, PGlite DB, folder storage, in-memory queue). Hosted mode with Supabase + Redis + container workers. |
| **Windows install complexity** | Low if agent-driven, medium-high if manual. Prereqs: Node 22+, FFmpeg, uv → one-liner `winget install OpenJS.NodeJS.LTS Gyan.FFmpeg astral-sh.uv`. Then `npm run setup` (downloads ~2.5 GB; `--lite` ~1 GB), then `npm start`, app at `http://localhost:3000`. |
| **API / CLI / MCP** | **MCP: first-class** — HTTP MCP server at `http://localhost:4100/mcp`. REST API (port 4000, bearer auth). **CLI: no standalone binary** — only npm scripts. Session-only routes (approve storyboard, manage keys) refuse agent keys/OAuth grants. |
| **External API deps** | Default local, offline-ish, free: local Kokoro TTS + local Whisper (`small.en`) + headless Chrome + FFmpeg. Optional: user's ElevenLabs key, Blotato API for social posting, PostHog only for hosted deployments. yt-dlp for reference-video downloads. User's LLM agent subscription/tokens = real recurring cost. |
| **GPU / RAM** | **No GPU required** — default is headless Chrome on SwiftShader (software). GPU acceleration opt-in via `CONTENTSKILLS_BROWSER_GPU`, Windows/macOS falls back to SwiftShader. Concurrency 4→8 when GPU active. Disk: ~2.5 GB full / ~1 GB lite + 3 GB-per-project frame cache. No official RAM minimum published. |
| **Security concerns** | (1) Local mode has no auth by design (loopback = the user). Remote: HTTPS-only non-loopback origins, bearer required on all API/MCP calls, 300 bad tokens/min throttle, generated agent bearer in protected `.data/mcp.json`. (2) Preview service executes the video's own JavaScript in a browser; requires `PREVIEW_PUBLIC_URL` on different origin from `WEB_PUBLIC_URL`. (3) Agent-executed install: installer is prose an LLM agent follows; prompt injection via third-party themes/templates is a supply-chain vector. (4) Hosted mode: RLS enabled with no policies, Supabase auth, Redis; hardening is user's job. (5) MIT covers code only; bundled third-party fonts & models keep their own licences. |
| **Overlap with Creator OS** | **High overlap** on production core: storyboard format + validation, pipeline (cut / face-detect / plan / render / check), 20 themes + ~1,000 effects/pieces/transitions/caption styles/charts/3D scenes/29 SFX, local TTS + transcription, preview/approval/notes web app, persistent brand style. Gaps: vertical short-form only, single-user/local-first, no multi-tenant admin, billing/plans, analytics, DAM, team approvals, non-vertical editing. |
| **Integration complexity** | Three tiers: (a) MCP surface — trivial, point agent at `http://localhost:4100/mcp`. (b) Asset/engine reuse — take `packages/library` + `packages/engine` + `pipeline/` (needs Node 22, FFmpeg, uv, headless Chrome; CPU-only on Windows). (c) Full platform adoption — multi-tenant path (Supabase auth/storage, Redis/BullMQ, `worker-render` containers, OAuth 2.1 for agent auth) — documented and complete, realistically 1–3 months plus continuous upstream sync. |
| **Long-term maintenance risk** | Medium-high. Repo created 2026-11-21, 205 commits, multiple commits per hour; effectively one vendor team (most commits co-authored by `claude`), thin bus factor; low reviewability of fast AI-generated stream makes rebasing/merging costly; bleeding-edge deps (`typescript ^7`, `vitest ^5`, `turbo ^2.11`) + Python/uv + downloaded-model runtime add breakage surface. 1,014 stars / 252 forks / 4 open issues indicate healthy uptake. Vendor incentives favour Blotato's hosted SaaS, so self-hosters may lag. |
| **Decision** | **Strong reference implementation / component donor** (render library, effect catalogue, storyboard schema, local TTS+ASR pipeline) under MIT. Weak as core dependency for multi-tenant platform until API surface is versioned and commit rate stabilises. Fork `packages/library` + `pipeline/` rather than tracking `main`. |

### 2.2 YouTube Automation Agent (darkzOGx/youtube-automation-agent)

| Dimension | Finding |
|---|---|
| **Verdict** | Strong functional overlap, permissive license, active but high-churn single-maintainer project. Best adopted as *reference/forkable service*, not embedded as a library. |
| **Latest commit** | Dec 21, 2026 — `81e0d54` "Pin checkout and Node setup to releases using the current Actions runtime". Prior bursts Dec 11, Dec 5, Nov 29, Nov 20, Oct 27 2026 |
| **License** | MIT — "Copyright (c) 2025 YouTube Automation Agent Contributors". SPDX `MIT` via GitHub API |
| **Languages** | JavaScript only (GitHub `language: JavaScript`); Node >=18.17.0 engine; no TS/Python of own (Python only as optional external `darkzseo` preflight) |
| **Version / scale** | v3.0.0; 5.4k stars, 1.7k forks, 25 open issues, repo size ~1.9 MB |
| **Windows install** | Moderate (~15–30 min, mostly config). `npm install`, `npx playwright install chromium`, bundled `ffmpeg-static`. No native-only blockers documented; `--with-deps` is Linux-only. Real friction is Google Cloud OAuth (Desktop-app client, test users, 7-day token expiry in Testing mode). |
| **API / CLI / MCP** | All three. REST on `:3456` (~60 routes documented), `bin/cli.js` via `npx youtube-automation-agent` (`create/demo/recipes/export-pack/receipt/mcp`), MCP stdio JSON-RPC 2.0 at `mcp/server.js` + `skills/.../SKILL.md`. |
| **External API deps** | Very high (optional but sprawling): 8 text providers + OpenRouter + Ollama/LM Studio; 6 TTS; 3 image/stock; 5 AI-video; YouTube Data v3 + Analytics APIs |
| **GPU / RAM** | No GPU required on cloud path (CPU-only Chromium + FFmpeg render). GPU only for "zero-key local" path (Ollama LLM + Kokoro/Piper TTS). Exact minimums not documented. |
| **Security posture** | Reasonable-by-default (binds `127.0.0.1`), but `API_KEY` is empty by default and required only for non-loopback mutating routes → misconfig = unauthenticated publish/generate |
| **Integration complexity** | Medium–High. Documented REST surface with workspace scoping (`x-workspace-id`), job model (`/api/jobs/:id`, resume/cancel), SSE stream (`/api/events`), `/health`, and asset download routes. No plugin/event-bus/SDK; own SQLite schema + workspace model; background scheduler runs in-process. |
| **Maintenance risk** | Medium–High. Bus factor 1, AI-co-authored bulk commits, hardcoded fast-moving model IDs, 25 open issues; 1.7k forks include re-uploads/typosquats. |
| **Decision** | **Strong functional overlap** with core production loop (research/topic selection, scripting, TTS narration, video generation, FFmpeg assembly, thumbnails, SEO metadata, human approval gates, scheduled publish, analytics/feedback). **Treat as build-vs-buy/complement candidate, not a thin integration.** Adopting it whole largely replaces a Creator OS production module rather than augmenting it. Could run as sidecar container and integrate over HTTP/MCP; MIT lets you fork and strip the dashboard if you want an embedded engine. |

### 2.3 motlab (staryone/motlab)

| Dimension | Finding |
|---|---|
| **Verdict** | Strong, unusually well-documented *"video as code"* renderer + review viewer + agent skills package. Technically credible and very active, but ~1 month old, effectively single-maintainer, no MCP server or programmatic API, executes LLM-authored HTML/JS in headless Chrome. **Treat as high-fit, medium-integration, medium-high adoption risk** — best adopted as renderer engine behind own orchestration, not as platform core. |
| **Latest commit** | 2026-12-13 (`947330e`, "Release 1.1.0"); v1.1.0 published 2026-12-13. Repo created 2026-11-16; 111 commits |
| **License** | Dual MIT OR Apache-2.0 (`LICENSE-MIT`, `LICENSE-APACHE`; package.json `"license": "MIT OR Apache-2.0"`) |
| **Languages** | JavaScript 809,980 B · Python 333,454 B · HTML 288,785 B. Plain ESM + JSDoc, no TypeScript, no build step. Node >=24 required |
| **Dependency footprint** | **One** npm dependency: `mediabunny 1.66.5` (exact-pinned, MPL-2.0). Runtime deps: Chrome/Edge/Brave/Chromium, ffmpeg+ffprobe, optional Python 3 (numpy/scipy/Pillow), optional Blender 4.2+ |
| **Windows install complexity** | Low–moderate, and Windows is the best-tested OS (maintainer develops on Win 11). `winget install OpenJS.NodeJS`, `Google.Chrome`, `Gyan.FFmpeg`, then `npm i -g @motlab/cli && npx @motlab/cli setup`, then `motlab doctor`. Friction: Node 24+ requirement; ffmpeg must be on PATH; nvm-for-Windows shim mode puts npm global bin off PATH — setup detects this and writes `motlab.cmd` into `~/.local/bin` plus prints the PATH line; dual-GPU laptops need `MOTLAB_GPU=default` to avoid wrong GPU. |
| **CLI / API / MCP** | **CLI: rich (~25 commands)** — `render, video, stills, events, check, depth, matte, sfx, audio-check, styles, start/edit/stop/restart, working, history, new, doctor, setup, update, uninstall`. **Local HTTP viewer server** on `127.0.0.1:4173` (port roams to 4190) with SSE stream `/p/<project>/__events`, file-watched hot reload, and documented `selection.json` review protocol. **MCP: none.** **Programmatic Node API: none** — `package.json` `exports` exposes only `./package.json`, and `"bin"` is the sole entry point. Any MCP wrapping is third-party. `--json` output exists on `styles` and `sfx` only. |
| **External API dependencies** | **No accounts, passwords, tokens or API keys anywhere** (explicit in SECURITY.md). Network touchpoints: npm registry (install); jsDelivr for pinned three.js/p5.js/GSAP/Anime.js/lottie-web/dotLottie/Theatre.js loaded by scene pages at render time; Hugging Face + jsDelivr for models on first use (Depth Anything V2 Small ~70 MB +27 MB CPU, SAM 2.1 tiny ~80 MB, LAION CLAP ~160 MB CPU / ~310 MB WebGPU, transformers.js 4.3.2 + onnxruntime-web cached in Chrome profile); Openverse + Kevin MacLeod's CC-BY catalogue for `get_sfx.py search`; GitHub for `motlab update` from a clone. Optional `earshot` needs torch + ~1.1 GB models. |
| **GPU / RAM** | **No GPU required** — CI renders E2E on Ubuntu + Windows without one; 42 s 1080×1920 project rendered in ~82 s on 2-core Ubuntu VPS. GPU gives ~2.8× (1080p) to ~4.5× (4K) speedup. No published RAM/VRAM minimum; runtime heuristics: `--parallel` defaults to 3, dropping on machines with <12 CPU threads or <3 GB free RAM. Reference hardware: Ryzen 7 5800H + RTX 3060 Laptop (dev), i5-8250U/Intel UHD 620, Apple M5, 2-core Linux VPS |
| **Security** | Threat model explicit: "Scene pages are trusted code, like any script you run." Core risk: agent-authored HTML/JS executes in your Chrome with canvas/WebGL, outbound fetches, and read access to served project folder. Mitigations: binds `127.0.0.1` only; 403 on any non-localhost Host; `--domain` requires ≥12-char password, HttpOnly+Secure+SameSite=Strict 30-day cookie, origin-checked writes, 5-wrong-passwords-per-minute throttle, random local token file; Chrome launched with extensions/component updates/background networking off; `--no-sandbox` added when running as root (container/VPS); one render at a time via `render.lock`; private GitHub Security Advisories with ≤1-week response. |
| **Overlap with Creator OS** | **Direct overlap** if Creator OS does code/template/AI-agent-driven video: programmatic motion-graphics/explainer/promo/ad rendering (720p→4K, MP4 + ProRes 4444 with alpha), timeline-free "scene as code" model, frame-accurate human review loop (click/box/pencil/time-range notes → `selection.json`), project versioning + checkpoint history + side-by-side compare, live reload + "agent is working" states, audio direction/synthesis/mixing/mastering to −14 LUFS / −1 dBTP + loudness QC, 4,973-style catalog, asset kits (2D/3D rigs, PBR/ORM), footage cut/trim, camera/tracking/matte/parallax compositing, mobile review of hosted viewer. Does NOT overlap: no AI image or video generation, no traditional NLE timeline for humans, no accounts/multi-tenancy/billing, no cloud render farm or job queue, no publishing/scheduling/analytics, no MCP/REST integration layer, no 3D authoring UI. |
| **Integration complexity** | Medium. Easy parts: `project.json` + `scene.html` (`<canvas id="c">`, `window.renderAt(t)`, `TOTAL`, `ready`, optional `EVENTS`) is a tiny, learnable contract; shell out to `motlab render/video/stills`; `selection.json` and `events.json` are machine-readable; `--json` on `styles` and `sfx`. Hard parts: **no API/MCP** → you own a CLI wrapper + exit-code/log parsing; integrating the viewer into your UX means fronting `127.0.0.1:4173` with `--domain` + reverse proxy, or waiting for planned hosted Studio; global per-user state (`~/.motlab/`, `%LOCALAPPDATA%\motlab`) is single-tenant — multi-tenant needs `MOTLAB_CACHE_DIR`/home isolation; skills are *prompt copies* installed to agent folders, updated by a separate channel from npm; render lock is global; experimental commands whose behavior may change within 1.x (check, depth, matte, sfx, audio-check, styles); Python (+numpy/scipy/Pillow, or torch for earshot) and Blender needed for richer paths. |
| **Long-term maintenance risk** | Medium-high. Positives: 1-day-old-to-1.1 release cadence, every commit ships tests, CI on Ubuntu/Windows/macOS including E2E renders, Dependabot active, minimal pinned deps, small readable codebase (fork-friendly), dual permissive license, documented stability promises. Negatives: effectively one maintainer (`staryone` authored nearly all commits); repo only ~4 weeks old and already churning API/features weekly (0→1.1 in a month); only the latest 1.x receives security fixes and 0.x gets none; benchmark/performance claims are self-reported on the author's laptop (no independent parity test); a large `Not tried` list in the docs; commercial upsell path on motlab.dev ("Studio waitlist") that could shift focus; Chrome/WebCodecs treadmill (encoder probe keyed per Chrome version; a Chrome auto-update mid-run broke CI on 2026-12-12). |
| **Decision** | **Adopt the engine, not the platform**: consume `motlab render/video/stills` as a pinned, containerized renderer; keep your own project model, scheduling, auth, and job queue. Add MCP yourself — the CLI + `selection.json` + `events.json` give everything needed for a thin MCP/HTTP facade. Guardrails before first run: render scene generation in a disposable container/VPS (no `--domain` exposure, no secrets in project folder), pre-warm depth/matte/sfx model downloads, budget ~3–4 GB free RAM per parallel batch. Legal: MIT/Apache engine is fine; review MPL-2.0 (mediabunny), LGPL-2.1 (p5.js) and GSAP's own Webflow license — all loaded at runtime, not vendored — before shipping to end users. Re-evaluate in 90 days on: contributor count, whether Studio stays additive or pulls features hosted-only, and whether a first-party API/MCP lands. |

### 2.4 WeftCut (WeftCut/WeftCut)

| Dimension | Finding |
|---|---|
| **Verdict** | Real, MIT-licensed, very active, technically impressive — but a *pre-1.0, single-maintainer desktop app* whose product is the GUI editor plus a loopback MCP surface. **Strong candidate for "agent-drivable editing engine we call out to,"** weak candidate for "component we embed headlessly in a server-side Creator OS pipeline." |
| **Existence / nature** | Exists. "Free, open-source AI video editor for macOS, Windows and Linux — drive the whole timeline from any MCP client." Created 2026-05-22, 4,316 commits, default branch `main`, org-owned but one person runs it |
| **Latest commit** | Dec 21, 2026 — `05df4d3`; same-day commit `cc7882d` = "release: 0.9.3". Previous release v0.9.2 published 2026-12-15. Commit velocity extreme (~4.3k commits in ~7 months, many co-authored by `claude`) |
| **License** | MIT, "Copyright (c) 2026 UncleChair" (`LICENSE`, read). Trademark carve-out for name/logo (`TRADEMARKS.md`). Installers bundle **GPLv3 `ffmpeg`/`ffprobe` sidecars** (subprocess only) and **LGPL-2.1+ shared libs** for in-process decode; `@weftcut/core` never links libav. ML background removal is *license-blocked* (RVM GPL-3.0, `@imgly/background-removal` AGPL). Pack-time gates (`after-pack-licensing.mjs`) enforce banners/manifests. |
| **Languages (bytes)** | TypeScript 20.71M · Rust 3.70M · JavaScript 1.20M · CSS 489k · Go 144k · HTML 140k · PowerShell 29k · NSIS 10k · WGSL 2.8k |
| **Entry points** | Electron main `apps/desktop/src/main/entry.ts`; renderer `src/renderer/index.html`; Rust core `native/` → `@weftcut/core` (`napi_backend.rs`); decode addon `native/decode` + `native/media` (`@weftcut/native-decode`, optional, failure just disables that engine); Go stdio MCP binary `apps/desktop/cli`; Motifs in an offscreen `BrowserWindow` over CDP |
| **Manifest** | Root `package.json`: `"license": "MIT"`, `private: true`, workspaces `apps/*`, `engines.node >=24`; **note: `version: 0.5.3` while releases are at 0.9.3** — release metadata is inconsistent |
| **Windows install complexity** | **As user: trivial** — `WeftCut-win-x64.exe` (NSIS) from releases; Windows 10/11 x64. No Homebrew needed. **From source: heavy, ~1 day of setup.** `docs/setup.md` prescribes five winget installs: Rustup (MSVC), **Visual Studio 2022 Build Tools with VCTools + Win11 SDK (~6 GB)**, LLVM (`libclang` for bindgen), Node 24 LTS, Go. Then `npm install` → `npm run bootstrap` (downloads Electron, *both* ffmpeg sets, builds two napi addons — "a fresh clone does not start without it") → `npm run dev`. Rust pinned to `1.98.1` plus `wasm32-unknown-unknown`. Runtime gotcha: with no `ffmpeg` reachable, Windows/macOS fall back to `ffmpeg-sidecar`'s `auto_download`, which **fails behind a SOCKS proxy**. |
| **API / CLI / MCP** | **MCP: yes, first-class, the core product.** Two transports: (a) **stdio** via the shipped Go binary — `weftcut mcp` (stdlib-only, static, BSD-3 Go runtime), plus subcommands `info`, `print-config`; (b) **Streamable HTTP on `127.0.0.1:<port>/mcp`** hosted in the Electron main process (`express` + SDK transport). Catalog is the union of a Rust tool table and TS tables (`MCP_TOOL_DEFS`, `MOTIF_TOOL_DEFS`, export tools). Exposes tools, **resources** (`media://{id}`, `project://session`, `composition://meter`, …) and prompts; ships a skill (`skills/weftcut/`) and a Claude/Agent Plugins content plugin (`plugins/weftcut/`). — `[docs/mcp.md](https://raw.githubusercontent.com/WeftCut/WeftCut/blob/main/docs/mcp.md)`. **Auth:** 32-byte hex bearer in `<userData>/mcp_auth.json` (`0600` POSIX, read-only mapped on Windows; **cannot be encrypted** because the separate `weftcut` binary reads it), constant-time compare, loopback-hardcoded bind, `allowedHosts` DNS-rebinding guard. Separate `companion_key.json` for the browser companion routes (a wrong key → 401; >1 KB control body → 413). **No public REST/cloud API and no headless mode.** Remote access is explicitly "out of scope"; one server per running instance; agents attach to the **open GUI project**, and `launch_weftcut` exists precisely to start the desktop app. Editing outside MCP is not a documented path. |
| **External API dependencies** | **No AI model is bundled**, and the installer ships no weights. **Optional cloud providers, user-configured, keys in the OS keyring (`safeStorage`)**, never in project files: speech-to-text "OpenAI Whisper and ElevenLabs Scribe (cloud)" alongside local **whisper.cpp / FunASR**; cloud TTS (`synthesize_speech`, `list_voices`); cloud VLM path (`describe_clip`). Tools that may reach the network are flagged `openWorldHint: true`, which the Agent panel's read/write split also reads (`docs/mcp.md`). **Network at runtime for binaries/models:** `ffmpeg` auto-download fallback (see above) and app-managed model downloads (ADR 0039). All app code is local-edit; nothing requires a WeftCut-account service (no accounts/pricing tier found). |
| **GPU / RAM requirements** | **Partially verified (gap).** Verified: pipeline is GPU-leaning — PixiJS v8 on WebGPU/WebGL, WebCodecs `VideoDecoder` pool, GPU YUV pack pass with PBO readback, `sharedTexture` on Windows, VA-API copy-back on Linux, opt-in native Rust playback on Windows, hardware *or* software encoders, H.264/HEVC/AV1/ProRes to 10-bit. Support surface: Windows 10/11 x64, macOS 13+ **Apple Silicon only**, Linux x86_64 glibc ≥2.28. **Not verified:** no published minimum RAM/VRAM numbers. My follow-up fetches of `docs/render.md`, the release pages and `weftcut.com` were blocked by rate limiting, so treat "how much RAM/VRAM for 4K or 10-bit export" as an **open item**. |
| **Security concerns (ranked)** | 1. **MCP server is the declared largest attack surface** (`SECURITY.md`): in scope is anything letting a client reach files/commands/state beyond the tool catalog. Mitigations are real (loopback bind, bearer, annotations, schema-checked args, single-writer actor, per-call `LogBus` audit, `isError` refusals naming accepted fields) but **token is plaintext on disk by design** and any local process reading it can drive the editor. 2. **Protocol handlers `weftcut-media://` and `motif://`** are named in-scope for traversal/scope escape. 3. **Motifs are user-authored web content executed by the app** — mitigated by offscreen window, `motif:` scheme, CSP `default-src 'none'`, and a project trust dialog no agent tool can bypass (`install_motif` etc. are deliberately **not** MCP tools; only the user trusts a project). Residual risk for Creator OS that regenerates Motifs automatically. 4. **Agent writes land live on the open project** (no copy, no edit locks; conflicting commits fail invariants and retry) — safety comes from checkpoints, undo, the Changes/diff view, `begin_agent_session` history lock, and an "Approve all / Revert all" gate. That review gate is an app-UI affordance, **not** an API a Creator OS can enforce. 5. **Supply chain:** build-time fetches of pinned-but-external ffmpeg binaries (gyan.dev, BtbN, martin-riedl.de) and app-managed model downloads; explicitly GPL/AGPL-tainted ML features are blocked rather than shipped. 6. **Governance:** pre-1.0, "a one-person project… best effort" security response (target: ack within a week), fixes only on latest release and `main`, no maintained branches. Report path: GitHub private advisory or the maintainer's personal email. |
| **Overlap with Creator OS** | **Direct overlap (real):** timeline/editing engine (frame-accurate trims, ripple delete, groups, nested compositions, keyframes/bézier curves), captions/transcription, role-based audio mixing and pause removal, transitions/effects/chroma key, **export/transcode** (H.264/HEVC/AV1/ProRes, 10-bit, HW or SW), **motion graphics as code** (Motifs: lower thirds, countdowns, WebGL), shot-change detection + clip descriptions, portable project packaging (`.wcpk` with media and fonts), and an **agent orchestration layer** (MCP catalog, session checkpoints, review/approve, `Ctrl+K` search). **Complementary:** publishing/scheduling/distribution to platforms, multi-tenant asset library/CMS, analytics, brand governance, batch/queue orchestration, cloud render farm. WeftCut supplies none of these and is not designed to run server-side. **Likely correct posture:** treat WeftCut as the **local human-in-the-loop edit/export workstation** that a Creator OS's agent drives via MCP — not as its rendering backend. |
| **Integration complexity** | **Low-to-moderate for MCP attach:** the app self-registers — "Settings → Agent → Copy setup prompt" or a config snippet per host (Codex, Claude Code/Desktop, Cursor, DeepSeek Harness, Generic) using `<userData>/cli/weftcut mcp`, plus an `mcp add` one-liner where the host's CLI can express it (`docs/mcp.md`). **Hard parts:** catalog size is large — gates cap 700-char descriptions (≤17 allowlisted at 1100) and a **158,000-byte compact tools array**, which is a real per-session context cost for your agent; catalog is generated from the built Rust addon (`npm run mcp:catalog:check`); connecting logic is per-host and config-file specific; HTTP direct goes stale when port/token rotate; session lifecycle (`begin/end_agent_session`), `HistoryLocked` on reverts, `tools/list_changed` on app launch/close all need handling. **High for anything deeper:** headless/batch rendering, server-side use, or embedding the editor requires forking a **~26 MB, 3-language + native-toolchain codebase** (TypeScript + Rust napi addons + Go + WGSL) with two ffmpeg lanes and license gates. MIT permits it; the engineering cost is the barrier. |
| **Long-term maintenance risks** | Bus factor = 1 (maintainer `UncleChair`; org exists only for name/domain/releases) — **High**. Pre-1.0 churn; config/format migrations already happening (0.7.x→0.9.x MCP entry rewrites; "features and UI/UX may change before v1.0.0") — **High**. Very high commit velocity with heavy AI co-authorship → frequent API/tool-catalog drift; pin versions and re-run catalog checks — **Medium-High**. Cutting-edge stack pinned hard (Electron 44, Node 24, Vite 8, TypeScript 7, React 19, napi-rs 3, Rust 1.98.1) → churn in build chain; source builds need VS Build Tools + libclang + Go — **Medium**. GPL/LGPL ffmpeg redistribution obligations pass to anyone who redistributes installers; three separate ffmpeg sources to track — **Medium**. Release hygiene nits: root `package.json` still says 0.5.3 at 0.9.3; no LTS/backport branches; security fixes latest-only — **Medium**. Platform coverage: macOS **Apple Silicon only**, Linux glibc ≥2.28, Windows x64 only; proxies break ffmpeg auto-download — **Low-Medium**. |
| **Decision** | **Treat as "agent-drivable editing engine we call out to,"** not as server-side backend. **Low-to-moderate for MCP attach**: the app self-registers via config snippet per host or `mcp add` one-liner. **High for anything deeper**: headless/batch rendering, server-side use, or embedding the editor requires forking a ~26 MB, 3-language + native-toolchain codebase (TypeScript + Rust napi addons + Go + WGSL) with two ffmpeg lanes and license gates. MIT permits it; engineering cost is the barrier. Could run as sidecar container and integrate over HTTP/MCP; good for Creator OS's "Review studio" / "Revision request" workflow where a human (or agent) opens the GUI, makes edits, exports, and the result is ingested. |

### 2.5 Explainer Video (doorlessai/explainer-video)

| Dimension | Finding |
|---|---|
| **Verdict** | Low strategic overlap with a Creator OS core (no script/idea/asset/publish layer), but high runtime cost (local Chrome + FFmpeg + Python + edge-tts) and non-trivial maturity risk (repo is ~2 weeks old, version already at 4.0.0). **Treat as evaluation candidate, not a dependency.** |
| **Repo identity** | `doorlessai/explainer-video`, org-owned, default branch `main`, not archived, 5,358 stars / 855 forks / 5 open issues, repo size ~292 MB (299,385 KB) |
| **Created** | 2026-12-06 |
| **Latest commit** | 2026-12-20T11:40:13Z — "feat: integrate the 132-example thumbnail gallery and clean artwork workflow" (author `kaomei`), 49 commits total; prior commits 2026-12-18 (PR #7 from `HEOJUNFO`), 2026-12-17 (OpenSpeaker TTS PR #6) |
| **License** | MIT (SPDX `mit`), declared in `package.json` `"license": "MIT"`, LICENSE file present, README says "Free for personal and commercial use" |
| **Languages** | GitHub primary language HTML; substantively: ES-module JavaScript (`core/*.mjs`, `styles/*/demo/index.html` with Three.js/WebGL/Canvas), Python (audio + imaging helpers), Markdown/JSON metadata (`STYLE.md`, `style.json`) |
| **Dependency manifest** | **Exactly two** runtime deps: `playwright-core ^1.50.0`, `three ^0.170.0`. **No `engines` field** (Node floor undocumented). ~10 npm scripts incl. `render`, `studio`, `mcp`, `test`. |
| **CLI** | `bin.explainer-video → core/cli.mjs`. Commands: `list`, `render <style-id|html>`, `studio [--port]`, `trailer`; plus `npx explainer-video <owner/repo|url|.>` to synthesize a launch MP4. Flags `--style`, `--aspect 16:9|9:16|both`, `--fps`, `--duration`, `--out`, `--webp`, `--voice`, `--silent`. |
| **API** | No REST/HTTP API surface. Programmatic entry point is the exported ES module function `renderExplainer({target, aspect, fps, duration, outMp4, ...})`; also `core/build-film.mjs#buildCompleteFilm`. Everything else is CLI-invoked. |
| **MCP** | Yes — stdio JSON-RPC 2.0, **zero-dependency**, registered as `explainer_video_studio` via `mcp_config.json` (`node ${PLUGIN_ROOT}/core/mcp/server.mjs`). Tools: `open_explainer_studio`, `list_explainer_styles`, `get_style_spec`; also exposes an `ui://explainer-video/studio.html` MCP-App resource + Antigravity `aux_pane` entrypoint. **Read-only discovery: it does not trigger renders.** |
| **Render pipeline** | Headless Chromium screenshots via `page.screenshot(jpeg)` per frame after `window.seekTo(t)`, piped as `image2pipe/mjpeg` into system `ffmpeg` (`libx264`, crf 18, yuv420p, +faststart). WebP/poster outputs shell out to Python + Pillow (`from PIL import Image`). |
| **Browser requirement** | `playwright-core` ships **no** browsers — the code discovers a system browser: macOS Chrome/Chromium/Canary/Brave/Edge; Linux `google-chrome`/`chromium`; **Windows `chrome.exe` in Program Files / Program Files(x86) / LocalAppData, plus `msedge.exe` fallback**; override with `CHROME_PATH`. Launch args include `--no-sandbox`, `--enable-webgl`, `--ignore-gpu-blocklist`, `--use-gl=angle`. |
| **Audio / external services** | Audio pipeline uses `core/audio/synth_audio.py` (`edge-tts`) + `mix_master.py` (‑14 LUFS mastering); third-party teardowns add Python 3 with NumPy, SciPy and edge-tts. Latest merge adds "OpenSpeaker as exclusive TTS & MCP sponsor". |
| **Windows reality check** | Cross-platform code paths exist (Edge fallback, `PROGRAMFILES`/`LOCALAPPDATA` probing, `resolvePythonBin()` helper), but a Japanese user reported needing to hand-edit `python3` → `python` on Windows. |
| **GPU / RAM** | **No GPU required** — headless Chrome with ANGLE/WebGL software-capable flags, frame-by-frame CPU screenshot capture. A GPU-less Linux arm64 run rendered **8s @1080p/15fps in 3m23s** (Node 22, Chromium 156, ffmpeg 5.1.9). Real RAM is dominated by Chrome + ffmpeg + Python. |
| **Overlap with Creator OS** | **Low-to-moderate**. Overlaps on: style/preset library (132 templates), deterministic HTML→MP4 rendering, 16:9 + 9:16 export, SRT captions, ‑14 LUFS audio mastering, style-selection UX. Does **not** overlap on: research/script writing (delegated to the agent), asset/B-roll management, timeline/multi-scene editing, voice licensing controls, approval workflow, publishing/scheduling/analytics. |
| **Integration complexity** | Medium. Cheap to shell out to `renderExplainer()` or the CLI; but you must provision Chromium+ffmpeg+Python in your worker image, wire your own job queue (renders are long-running, synchronous, no progress events), and extend/patch the MCP server if you want render-triggering tools. |
| **Long-term maintenance risk** | **High**. Repo 2 weeks old at HEAD; version went **1.0.0 → 4.0.0 in ~9 days** (per a 2026-12-15 write-up vs. `4.0.0` today); single dominant maintainer + AI co-authored commits; 5 open issues and thin issue history; interface contracts (`window.READY`, `window.seekTo`, `window.DUR`) are undocumented-in-code coupling points; `edge-tts` reliance is a third-party-endpoint fragility; sponsor-driven TTS swap shows commercial direction can change. |
| **Decision** | **Treat as evaluation candidate, not a dependency**. Worth a time-boxed spike (one style render + `--voice` path on a Windows box) to benchmark against your own renderer; do not make it a load-bearing component of Creator OS while the version is moving 1.0→4.0 in days and narration depends on an unofficial TTS endpoint. |

### 2.6 Vibe (thewh1teagle/vibe)

| Dimension | Finding |
|---|---|
| **Identity & provenance** | `thewh1teagle/vibe` — "Transcribe on your own!"; created 2024-01-08; 1,972 commits; default branch `main` |
| **Latest commit** | 2026-12-01T23:28:13Z — "Promote 3.4.0 to stable" (`0a957b0`); sibling commits same day: "Bump version to 3.4.0…" and "Engine: fix macOS 12 and old-runtime Windows crashes, typed GPU errors" |
| **Latest release** | **v3.4.0**, published 2026-12-01T22:31Z, "Signed and notarized on macOS and Windows" |
| **License** | **MIT** (Copyright 2024 thewh1teagle); also `license = "MIT"` in both Cargo workspaces |
| **Languages** | Rust 1.69 MB, TypeScript 1.42 MB, Python 266 KB, C++ 113 KB, C 48 KB, CSS 45 KB, JS 15 KB, NSIS 5.7 KB, HTML, Shell |
| **Architecture** | Tauri v2 desktop app (Rust + React/TS) that **spawns a separate Rust sidecar `vibe-server`** over local HTTP. `server/` is its own Cargo workspace with in-tree ggml bindings (`whisper-rs`, `parakeet-rs`, `nemotron-rs`, `zipformer-rs`, `vad-rs`, `nemotron-diarize-rs`). The binary is **not built from this repo by default** — CI downloads a prebuilt `server-v*` prerelease pinned by `.server-version` (**currently `v0.6.19**`). ffmpeg is bundled on macOS/Windows and passed via `VIBE_SERVER_FFMPEG_PATH`. |
| **Windows install complexity** | **End users**: installer-based (NSIS package artifacts appear in the language stats; updater ships `latest.json`). **Developers/CI**: needs `pnpm`, `uv`, Cargo, `chore` (installed via PowerShell `irm … | iex`), `chore setup` to fetch sidecars, then `pnpm exec tauri build`; the *engine* is not built in-tree unless you run `chore server-build`, which pulls prebuilt ggml libs. Windows code signing references Windows SDK + self-signed cert. **Verdict for Creator OS**: don't consume the Tauri app; ship/consume `vibe-server` or call the running app's local server. Building ggml/Vulkan on Windows ourselves is the expensive path — the project deliberately avoids it by using released server binaries. |
| **API / CLI / MCP** | **CLI — yes.** `vibe-server <transcribe|serve|pull|devices>`: `transcribe model audio` with `--language`, `--translate`, `--word-timestamps`, `--vad-model`, `--gpu-device`, `--threads`, `--beam-size`, etc.; `serve --host 127.0.0.1 --port <n>` (default port **0 → ephemeral**); `pull <url>`; `devices` (JSON GPU list). **HTTP API — yes, OpenAI-compatible, self-documenting.** Axum routes: `GET /health`, `GET /ready`, `GET /skill` (agent instructions as markdown), `POST /v1/models/load`, `POST /v1/models/metadata`, `GET|DELETE /v1/models`, `POST /v1/audio/transcriptions` (multipart `file`), plus **Swagger UI at `/docs`** and `/openapi.json`. Body limit `15 << 30` (15 GiB). Errors are JSON `{error:{code,message}}` with actionable codes (`no_model`, `busy`, `gpu_error`, `gpu_out_of_memory`, `out_of_memory`, `disk_full`, `invalid_audio`). The server prints a JSON ready handshake (`{"status":"ready","port":…}`) to stdout so a parent process can discover the ephemeral port. **MCP — not found.** No MCP server, and no `.mcp.json` in the repo root. What the README calls "agent skills" is `GET /skill` markdown plus a `.claude/skills/` directory — i.e. Claude-Code-style skill instructions, **not** an MCP protocol endpoint. MCP would have to be written by us as a thin wrapper over the HTTP API. |
| **External dependencies (network egress at runtime)** | **Anthropic Claude API** — transcript summarization (opt-in feature). **Ollama** — optional local LLM analysis. **Aptabase telemetry** — `tauri-plugin-aptabase` from a *forked Git branch*; anonymous UUID install id; keys are build-time env vars and optional in dev. **Model downloads** — catalog-driven with sha256 verification of ggml/ONNX-style model files; **yt-dlp** for YouTube/Vimeo/etc.; **ffmpeg** bundled; **iroh** P2P relay for the phone-handoff feature. Core transcription itself is **fully offline** — good fit for Creator OS that must not send client footage out. |
| **GPU / RAM** | **Optimized for Nvidia/AMD/Intel via Vulkan and CoreML**; CPU fallback is designed in (`gpu_error`/`gpu_out_of_memory` → retry with `"no_gpu": true`), and `vibe-server devices` enumerates GPU devices with type `gpu`/`igpu`. GPU device index is selectable via `--gpu-device`. **Not verified:** minimum RAM/VRAM figures, model file sizes, and VRAM requirements per model. The design assumes a model is fully loaded and `out_of_memory` means "pick a smaller model", but no published numbers were found. |
| **Security & privacy posture** | **Policy:** `SECURITY.md` exists — GitHub Security Advisory reporting, DM via Discord as fallback, **fixes only for the latest released version**. **Recent audit already remediated a serious batch** (commit "Harden downloads, yt-dlp, telemetry and the webview"): yt-dlp option injection, unchecked downloads, file paths leaking into telemetry, **missing CSP**, remote images in rendered Markdown, a shared temp folder across users, and unpinned ffmpeg. Model catalog became the single source for URLs+hashes. **Local HTTP API has no auth** — no auth middleware in the router; safety relies on binding `127.0.0.1` and on no CORS layer. Practical mitigations if we embed it: bind loopback, treat the port as a shared secret, and be aware any local process can call it. Sending server-side **local file paths** is explicitly gated behind `VIBE_SERVER_ALLOW_LOCAL_PATH=1`. **Kill-awake, global shortcuts, autostart, tray, single-instance, `devtools`, `macos-private-api`, `unsafe-headers` for Ollama** in the desktop crate = broad privileged surface if we ever ship the app itself. |
| **Overlap with Creator OS** | **High** in the STT+subtitle/diarization layer: audio/video → transcript, multilingual, translate-to-English; subtitle/caption output SRT/VTT, word timestamps, "stable timestamps mode (VAD-backed, movie-grade)"; speaker diarization (in-process via `diarize-rs`), batch transcription. **Medium** in the summarize/translate layer: export to TXT/HTML/PDF/JSON/DOCX, summarize via Claude/Ollama, translate. **None** in video editing, rendering, timeline/NLE, asset management, scheduling, publishing. **Net**: Vibe is a *transcription/STT subsystem*, not a production suite. **Overlaps precisely** in the STT+subtitle+diarization layer — which is exactly the piece most Creator OS platforms would otherwise build or buy. **Bring no editor/timeline/render surface**, so it is a **component, not a competitor**. |
| **Integration complexity** | **Low-Medium (engineering), Medium (packaging).** **Cheap path**: run `vibe-server serve --host 127.0.0.1 --port 0`, read the ready JSON on stdout for the port, `POST /v1/audio/transcriptions` with the OpenAI-compatible multipart `file`, or shell out `vibe-server transcribe`. Swagger/OpenAPI gives us a generated client. **Friction points to budget for**: 1. Sidecar distribution is undocumented as standalone — the server ships as `server-v*` prerelease artifacts consumed by the desktop app's `chore setup`, not as a cleanly versioned product for third parties. We'd be pinning to prerelease tags. 2. Single-model mutex, one job at a time — a second request blocks and then fails `busy` after 15 s; a render farm needs our own queue in front. 3. Ephemeral port + stdout handshake protocol must be implemented on our side. 4. Model management is our problem — the server only loads a model by local path; the catalog/logic lives in the desktop app. 5. Windows/Linux/macOS need the right ggml/Vulkan runtime per machine; the project's own history shows platform-runtime regressions (old-Windows crashes, Vulkan exceptions, Intel-Mac Metal). 6. **No MCP** — if Creator OS wants agent-driven transcription, we write that adapter. |
| **Long-term maintenance risk** | **Medium-High**. Bus factor 1. Every commit in the recent feed is authored by `thewh1teagle`; `CONTRIBUTE.md` is referenced as "Pull requests are limited to a few collaborators". Very high churn (~1,972 commits since Jan 2024, and **four releases in ~3 weeks**: 3.3.5 → 3.3.6 → 3.3.7 → 3.3.8, then 3.4.0), with server bumps `0.6.16 → 0.6.17 → 0.6.19` interleaved. An API-consuming integration will need to re-test frequently. Forked/unpinned dependencies: `cpal` from a personal fork branch, `tauri-plugin-aptabase` from a fork branch, `tauri-nspanel` pinned to a rev, plus in-tree patched ggml with revision bumps. Upstream breakage here lands in our build. **MIT license is the mitigation**: we can fork or vendor `server/` and walk away, but the fork costs us the native ggml/Vulkan/Metal maintenance the team currently absorbs. **Unverified but material**: license terms of the non-Whisper models (Parakeet/Nemotron weights are from NVIDIA) — the repo is MIT, but **model weights are not covered by that MIT grant**. Must be cleared before commercial Creator OS use. |
| **Decision** | **Integrate as a vendored/optional STT provider**, not as a platform dependency. **Consume `vibe-server`'s OpenAI-compatible `POST /v1/audio/transcriptions` (plus SRT/word-timestamps output) behind our own queue and abstraction**; keep a second STT backend (e.g. direct whisper.cpp or a hosted API) behind the same interface so the single-maintainer churn and prerelease-tag pinning never become a release blocker. Value is high in the caption/subtitle/diarization layer; risk is concentrated in bus factor, weekly server-version churn, unauthenticated localhost API, and uncleared model-weight licensing. |

## 3. Integration Decision Matrix

| Repository | Decision | Integration Approach | Estimated Effort | Risk |
|---|---|---|---|---|
| **ContentSkills** | **ACCEPTED — Component Donor** | Fork `packages/library` + `pipeline/`; consume MCP surface (`http://localhost:4100/mcp`); reuse storyboard schema, pipeline (cut / face-detect / plan / render / check), local TTS+ASR, preview/approval web app, 20 themes + 1000 effects. Keep Creator OS as primary orchestration. | Medium (1–2 weeks) | Medium — repo velocity high, bleeding-edge deps, thin bus factor; fork rather than track `main` |
| **YouTube Automation Agent** | **REJECT — Embed, EVALUATE AS REFERENCE** | Do not embed. Run as sidecar container via HTTP/MCP; or fork and strip dashboard for embedded engine. Use as reference for production loop (research→script→TTS→video→thumbnails→SEO→approval→publish→analytics). | Low (1 week for reference integration) | Medium-High — bus factor 1, model-ID churn, 1.7k forks with re-uploads; pin commit SHA, avoid tracking `master` |
| **motlab** | **ACCEPTED — Renderer Engine** | Consume `motlab render/video/stills` as a pinned, containerized renderer; keep own project model, scheduling, auth, job queue; add MCP facade yourself; CLI + `selection.json` + `events.json` give thin MCP/HTTP facade. Guardrails: render in disposable container/VPS, pre-warm model downloads, budget ~3–4 GB free RAM per parallel batch. | Medium (2–3 weeks) | Medium-high — only latest 1.x receives security fixes, 0.x gets none; benchmark/performance claims self-reported; Chrome/WebCodecs treadmill; re-evaluate in 90 days |
| **WeftCut** | **ACCEPTED — Human-in-the-Loop Editor** | Treat as local human-in-the-loop edit/export workstation driven via MCP; not as server-side backend. Low-to-moderate MCP attach (config snippet per host or `mcp add` one-liner); high for deeper integration (fork ~26 MB codebase). Use for "Review studio" / "Revision request" workflow where human/agent opens GUI, makes edits, exports, result ingested. | Low (1 week for MCP attach) | Medium-High — bus factor 1, pre-1.0 churn, config/format migrations, cutting-edge stack (Electron 44, Node 24, Vite 8, TS 7, React 19, napi-rs 3, Rust 1.98.1); GPL/LGPL ffmpeg redistribution obligations |
| **Explainer Video** | **EVALUATION CANDIDATE ONLY** | Time-boxed spike (one style render + `--voice` path on Windows) to benchmark against own renderer; do not make load-bearing component while version moves 1.0→4.0 in days and narration depends on unofficial TTS endpoint. | Low (3–5 days spike) | High — repo 2 weeks old, version 1.0.0→4.0.0 in ~9 days, single maintainer, `edge-tts` fragility, sponsor-driven TTS swap shows commercial direction can change |
| **Vibe** | **ACCEPTED — Optional STT Provider** | Consume `vibe-server`'s OpenAI-compatible `POST /v1/audio/transcriptions` (plus SRT/word-timestamps) behind own queue and abstraction; keep second STT backend (direct whisper.cpp or hosted API) behind same interface so single-maintainer churn/prerelease-tag pinning never becomes release blocker. Value high in caption/subtitle/diarization layer; risk concentrated in bus factor, weekly server-version churn, unauthenticated localhost API, uncleared model-weight licensing. | Low (1 week for adapter + queue) | Medium-High — bus factor 1, weekly server-version churn (3.3.5→3.3.6→3.3.7→3.3.8→3.4.0 in ~3 weeks), unauthenticated localhost API, model-weight licensing unclear (Parakeet/Nemotron from NVIDIA, not covered by MIT grant) |

## 4. Recommended Integration Plan

### Phase 0 — Baseline (Complete)
- Inspected complete Creator OS repository
- Documented existing architecture, dependencies, routes, agents, databases, services, tests and outstanding issues
- Saved baseline report at `docs/VIDEO_ECOSYSTEM_AUDIT.md`

### Phase 1 — Repository Evaluation (Complete)
- Researched all 6 candidate repositories
- Produced integration decision matrix (above)
- Verified source code, licenses, requirements and compatibility

### Phase 2 — Architecture Design (Next)
- Produce updated architecture diagram
- Integration dependency graph
- Data flow diagram
- Agent responsibility matrix
- Video engine interface (based on existing `video_providers.py` + new adapters)
- Database impact assessment
- Security assessment

### Phase 3 — Primary Integration (ContentSkills)
- Fork `packages/library` + `pipeline/` from ContentSkills
- Consume MCP surface (`http://localhost:4100/mcp`)
- Reuse storyboard format + validation
- Reuse pipeline (cut / face-detect / plan / render / check)
- Reuse 20 themes + ~1,000 effects/pieces/transitions/caption styles/charts/3D scenes/29 SFX
- Integrate local TTS + Whisper (transcription)
- Reuse preview/approval/notes web app
- Persistent brand style ("your colours, fonts, captions")
- Adapter for Creator OS workflow (not full platform adoption)
- Test integration independently

### Phase 4 — motlab Renderer Integration
- Containerize `motlab render/video/stills` as pinned renderer
- Keep Creator OS model/scheduling/auth/job queue
- Add MCP facade (CLI + `selection.json` + `events.json`)
- Guardrails: render in disposable container/VPS, pre-warm model downloads, budget ~3–4 GB free RAM per parallel batch
- Test rendering of styled videos

### Phase 5 — Vibe STT Integration
- Run `vibe-server serve --host 127.0.0.1 --port 0`
- Read ready JSON on stdout for port
- `POST /v1/audio/transcriptions` with OpenAI-compatible multipart `file`
- Adapter for SRT/word-timestamps output
- Keep second STT backend (whisper.cpp or hosted API) behind same interface

### Phase 6 — WeftCut Review Studio
- Configure MCP attach for Creator OS "Review studio" / "Revision request" workflow
- Allow human/agent to open GUI, make edits, export, ingest result
- Do not embed editor headlessly in server-side pipeline

### Phase 7 — Security and QA
- Run automated tests
- Real rendering tests
- Browser E2E tests
- Security checks
- Fix critical and high-priority issues

### Phase 8 — Production Readiness
- Fresh installation validation
- Windows startup
- Environment configuration
- Database migrations
- Service health
- Background task execution
- Job recovery
- Logging
- Storage cleanup
- Build and deployment documentation

## 5. Summary

### Accepted Integrations
1. **ContentSkills** — as component donor (storyboard, pipeline, TTS/ASR, themes, effects, preview/approval)
2. **motlab** — as renderer engine (code-driven motion graphics, scene-as-code, human review loop)
3. **WeftCut** — as human-in-the-loop edit/export workstation (MCP-driven review/approval)
4. **Vibe** — as optional STT provider (transcription, subtitles, diarization)

### Evaluated Only
- **YouTube Automation Agent** — reference only, not embedded
- **Explainer Video** — time-boxed spike only

### Rejected for Integration
- None rejected entirely; all have value in specific niches

### Net Creator OS Value
- Enhanced production core with ContentSkills storyboard/pipeline/TTS/ASR
- Code-driven rendering capability via motlab
- Human review/approval workflow via WeftCut MCP
- High-quality subtitle/diarization via Vibe STT
- Preserved existing architecture, database, UI, authentication, agent orchestration
- No paid APIs mandatory — faceless video works without paid generation API
- Hardware-aware: GTX 1050 3 GB VRAM, 6.3 GB RAM respected throughout

### Outstanding Issues
- ContentSkills fork maintenance (monitor velocity, pin commit SHA)
- motlab version stability (re-evaluate in 90 days)
- WeftCut MCP catalog size cost (700-char descriptions capped at ≤17 allowlisted)
- Vibe model-weight licensing (clarify before commercial use)
- Full production deployment (Docker, reverse proxy, HTTPS) not yet verified
- CI/CD (GitHub Actions) not yet added
- Broader security audit beyond video engine upload route not performed
- Performance testing under load not done
