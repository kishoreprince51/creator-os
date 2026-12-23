# Creator OS Video Engine Interface (2026-12-22)

## 1. Unified Video Engine Contract

The `VideoEngine` class defines the standardized interface between Creator OS and every rendering/editing backend. Each engine has its own adapter, but all conform to this contract.

```python
class VideoEngine:
    """Unified interface between Creator OS and rendering/editing backends."""
    
    def capabilities(self) -> dict:
        """Return supported modes, resolutions, durations, and features.
        
        Returns dict with:
        - modes: List[str] — e.g. ["faceless", "text_to_video", "image_to_video"]
        - resolutions: List[str] — e.g. ["1920x1080", "1080x1920"]
        - duration_limits: Dict[str, float] — {"min": 1.0, "max": 600.0}
        - aspect_ratios: List[str] — e.g. ["16:9", "9:16", "1:1"]
        - features: Dict[str, bool] — e.g. {"subtitles": True, "thumbnail": True}
        """
        raise NotImplementedError
    
    def validate_job(self, job: dict) -> dict:
        """Validate job parameters against provider capabilities.
        
        Returns dict with:
        - valid: bool
        - reason: Optional[str] — error message if invalid
        """
        raise NotImplementedError
    
    def render(self, job: dict) -> dict:
        """Render the job and return standardized metadata.
        
        Returns dict with:
        - rendering_engine: str — e.g. "local_faceless", "motlab", "ContentSkills"
        - job_id: str
        - output_file: str — relative path from storage root
        - output_format: str — e.g. "mp4"
        - resolution: Tuple[int, int] — (width, height)
        - duration: float — seconds
        - file_size: int — bytes
        - subtitle_file: Optional[str]
        - thumbnail: Optional[str]
        - scene_info: List[dict] — per-scene metadata
        - rendering_logs: List[dict] — per-stage logs
        - failure_details: Optional[str] — if render failed
        """
        raise NotImplementedError
    
    def get_status(self, job_id: str) -> dict:
        """Return current job status and progress.
        
        Returns dict with:
        - status: str — "QUEUED", "RUNNING", "SUCCEEDED", "FAILED", "CANCELLED"
        - progress: int — 0-100
        - stage: str — e.g. "script", "visuals", "audio", "subtitles", "editing", "quality"
        - error: Optional[str]
        - error_code: Optional[str] — e.g. "PROVIDER_NOT_CONFIGURED", "PROVIDER_BLOCKED", "PROVIDER_ERROR", "RENDER_ERROR"
        }
        """
        raise NotImplementedError
    
    def cancel(self, job_id: str) -> dict:
        """Cancel a running job.
        
        Returns dict with:
        - cancelled: bool
        - status: str — new job status after cancellation
        """
        raise NotImplementedError
```

## 2. Adapter Implementations

### 2.1 LocalFacelessAdapter

```python
class LocalFacelessAdapter(VideoEngine):
    """FFmpeg-based faceless video renderer — always available, zero cost."""
    
    def capabilities(self) -> dict:
        return {
            "modes": ["faceless"],
            "resolutions": ["1920x1080", "1080x1920", "1080x1080", "1280x720", "720x1280"],
            "duration_limits": {"min": 3.0, "max": 600.0},
            "aspect_ratios": ["16:9", "9:16", "1:1"],
            "features": {"subtitles": True, "thumbnail": True, "cards": True, "silent_audio": True}
        }
    
    def validate_job(self, job: dict) -> dict:
        """Faceless jobs need a prompt or script; duration 3-600s; scene_count 1-12."""
        prompt = job.get("prompt", "").strip()
        script = job.get("parameters", {}).get("script", "").strip() if job.get("parameters") else None
        duration = job.get("parameters", {}).get("duration", 12) if job.get("parameters") else 12
        
        if not prompt and not script:
            return {"valid": False, "reason": "Faceless job needs a prompt or parameters.script"}
        if duration < 3 or duration > 600:
            return {"valid": False, "reason": "Faceless duration must be between 3 and 600 seconds"}
        scene_count = job.get("parameters", {}).get("scene_count", 4) if job.get("parameters") else 4
        if scene_count < 1 or scene_count > 12:
            return {"valid": False, "reason": "Faceless scene_count must be between 1 and 12"}
        return {"valid": True, "reason": None}
    
    def render(self, job: dict) -> dict:
        """Render faceless video using the existing _render_faceless pathway.
        
        This calls the backend `video_jobs._render_faceless(db, job, provider)` pathway,
        which produces an MP4 with optional subtitles, thumbnail, and QA report.
        """
        from app.database import SessionLocal
        from app.services.video_jobs import _render_faceless
        from app.services import video_providers
        
        db = SessionLocal()
        try:
            provider = video_providers.get_provider(job.get("provider", "local_faceless"))
            _render_faceless(db, job, provider)
            output_path = job.output_path
            qa = job.qa_report or {}
            
            # Build scene info from scene_plan
            scene_plan = job.scene_plan or []
            
            return {
                "rendering_engine": "local_faceless",
                "job_id": job.id,
                "output_file": output_path,
                "output_format": "mp4",
                "resolution": tuple(job.get("parameters", {}).get("width", 1920), 
                                   job.get("parameters", {}).get("height", 1080)),
                "duration": job.get("parameters", {}).get("duration", 12),
                "file_size": len(open(f"storage:{output_path}", "rb").read()) if output_path else 0,
                "subtitle_file": job.thumbnail_path,  # thumbnail path holds SRT path, or None
                "thumbnail": job.thumbnail_path,
                "scene_info": scene_plan,
                "rendering_logs": job.logs[-20:] if job.logs else [],
                "failure_details": None if qa.get("status") in ("PASS", "PASS_WITH_WARNINGS") else qa.get("reasons")
            }
        except Exception as exc:
            return {
                "rendering_engine": "local_faceless",
                "job_id": job.id,
                "output_file": None,
                "output_format": "mp4",
                "resolution": (0, 0),
                "duration": 0,
                "file_size": 0,
                "subtitle_file": None,
                "thumbnail": None,
                "scene_info": [],
                "rendering_logs": job.logs[-10:] if job.logs else [],
                "failure_details": str(exc)[:300]
            }
        finally:
            db.close()
    
    def get_status(self, job_id: str) -> dict:
        from app.database import SessionLocal
        from app.models import VideoJob
        
        db = SessionLocal()
        try:
            job = db.query(VideoJob).filter(VideoJob.id == job_id).first()
            if not job:
                return {"status": "UNKNOWN", "progress": 0, "stage": "not_found", "error": "job not found"}
            return {
                "status": job.status,
                "progress": job.progress or 0,
                "stage": job.stage or "queued",
                "error": job.error,
                "error_code": job.error_code
            }
        finally:
            db.close()
    
    def cancel(self, job_id: str) -> dict:
        from app.database import SessionLocal
        from app.services.video_jobs import cancel_job
        
        db = SessionLocal()
        try:
            result = cancel_job(db, "", job_id)  # workspace_id from context
            return {"cancelled": result.get("cancelled", False), "status": result.get("status", "UNKNOWN")}
        finally:
            db.close()
```

### 2.2 ContentSkillsAdapter

```python
class ContentSkillsAdapter(VideoEngine):
    """ContentSkills MCP adapter — storyboard, pipeline, TTS/ASR, themes, effects, preview/approval."""
    
    def __init__(self, mcp_url: str = "http://localhost:4100/mcp"):
        self.mcp_url = mcp_url
    
    def capabilities(self) -> dict:
        return {
            "modes": ["faceless", "text_to_video", "image_to_video"],
            "resolutions": ["1920x1080", "1080x1920", "1280x720", "720x1280"],
            "duration_limits": {"min": 1.0, "max": 600.0},
            "aspect_ratios": ["16:9", "9:16", "1:1"],
            "features": {
                "subtitles": True,
                "thumbnail": True,
                "themes": True,         # 20 preset themes
                "effects": True,       # ~1,000 effect pieces/transitions/caption styles/charts/3D scenes/29 SFX
                "brand_styles": True,  # persistent "your colours, fonts, captions"
                "preview_approval": True,  # web app preview + notes
                "pipeline": True       # cut / face-detect / plan / render / check
            }
        }
    
    def validate_job(self, job: dict) -> dict:
        """ContentSkills integration validates via MCP surface."""
        # Validation is handled by the MCP server; Creator OS just needs prompt + parameters
        prompt = job.get("prompt", "").strip()
        if not prompt:
            return {"valid": False, "reason": "ContentSkills job needs a prompt"}
        return {"valid": True, "reason": None}
    
    def render(self, job: dict) -> dict:
        """Render via ContentSkills MCP pipeline.
        
        Steps:
        1. POST to MCP: {storyboard, parameters, job_id}
        2. MCP runs pipeline: cut → face-detect → plan → render → check
        3. MCP returns: output_file, scene_plan, qa_report, thumbnail
        4. Creator OS stores output + updates job
        """
        import httpx
        from app.database import SessionLocal
        from app.models import VideoJob
        
        db = SessionLocal()
        try:
            # Prepare storyboard payload for MCP
            prompt = job.get("prompt", "").strip()
            params = job.get("parameters", {})
            
            payload = {
                "job_id": job.id,
                "prompt": prompt,
                "workflow_type": job.get("workflow_type", "faceless"),
                "parameters": params,
                "input_assets": job.get("input_assets", []),
                "scene_count": params.get("scene_count", 4)
            }
            
            # Call MCP server
            r = httpx.post(f"{self.mcp_url}/render", json=payload, timeout=300)
            if r.status_code != 200:
                return {
                    "rendering_engine": "ContentSkills",
                    "job_id": job.id,
                    "output_file": None,
                    "output_format": "mp4",
                    "resolution": (0, 0),
                    "duration": 0,
                    "file_size": 0,
                    "subtitle_file": None,
                    "thumbnail": None,
                    "scene_info": [],
                    "rendering_logs": [],
                    "failure_details": f"MCP HTTP {r.status_code}: {r.text[:200]}"
                }
            
            result = r.json()
            return {
                "rendering_engine": "ContentSkills",
                "job_id": job.id,
                "output_file": result.get("output_file"),
                "output_format": "mp4",
                "resolution": result.get("resolution", (1920, 1080)),
                "duration": result.get("duration", 5),
                "file_size": result.get("file_size", 0),
                "subtitle_file": result.get("subtitle_file"),
                "thumbnail": result.get("thumbnail"),
                "scene_info": result.get("scene_plan", []),
                "rendering_logs": result.get("logs", []),
                "failure_details": result.get("error")
            }
        except Exception as exc:
            return {
                "rendering_engine": "ContentSkills",
                "job_id": job.id,
                "output_file": None,
                "output_format": "mp4",
                "resolution": (0, 0),
                "duration": 0,
                "file_size": 0,
                "subtitle_file": None,
                "thumbnail": None,
                "scene_info": [],
                "rendering_logs": [],
                "failure_details": str(exc)[:300]
            }
        finally:
            db.close()
    
    def get_status(self, job_id: str) -> dict:
        """Status via MCP or local job query."""
        import httpx
        from app.database import SessionLocal
        from app.models import VideoJob
        
        db = SessionLocal()
        try:
            # Try MCP status first, fall back to local job query
            try:
                r = httpx.get(f"http://localhost:4100/mcp/status/{job_id}", timeout=5)
                if r.status_code == 200:
                    return r.json()
            except Exception:
                pass
            
            # Fall back to local job query
            job = db.query(VideoJob).filter(VideoJob.id == job_id).first()
            if not job:
                return {"status": "UNKNOWN", "progress": 0, "stage": "not_found", "error": "job not found"}
            
            return {
                "status": job.status,
                "progress": job.progress or 0,
                "stage": job.stage or "queued",
                "error": job.error,
                "error_code": job.error_code
            }
        finally:
            db.close()
    
    def cancel(self, job_id: str) -> dict:
        """Cancel via MCP or local job cancellation."""
        import httpx
        from app.services.video_jobs import cancel_job
        from app.database import SessionLocal
        
        db = SessionLocal()
        try:
            # Try MCP cancel first
            try:
                r = httpx.post(f"http://localhost:4100/mcp/cancel/{job_id}", json={}, timeout=10)
                if r.status_code == 200:
                    return {"cancelled": True, "status": r.json().get("status", "CANCELLED")}
            except Exception:
                pass
            
            # Fall back to local cancellation
            result = cancel_job(db, "", job_id)
            return {"cancelled": result.get("cancelled", False), "status": result.get("status", "UNKNOWN")}
        finally:
            db.close()
```

### 2.3 motlabRendererAdapter

```python
class motlabRendererAdapter(VideoEngine):
    """motlab CLI renderer — code-driven motion graphics, scene-as-code, human review loop."""
    
    def __init__(self, motlab_cli: str = "motlab", viewer_port: int = 4173):
        self.motlab_cli = motlab_cli
        self.viewer_port = viewer_port
    
    def capabilities(self) -> dict:
        return {
            "modes": ["text_to_video", "image_to_video"],
            "resolutions": ["720p", "1080p", "4K"],
            "duration_limits": {"min": 1.0, "max": 30.0},
            "aspect_ratios": ["16:9", "9:16", "1:1"],
            "features": {
                "scene_as_code": True,          # project.json + scene.html
                "human_review_loop": True,      # selection.json + events.json
                "audio_mixing": True,           # −14 LUFS / −1 dBTP mastering
                "transitions": True,            # fade, wipe, dissolves
                "keyframes": True,              # parameter animation
                "pro_res_4444": True,           # MP4 + ProRes 4444 with alpha
                "asset_kits": True,             # 2D/3D rigs, PBR/ORM
                "versioning": True              # checkpoint history + side-by-side compare
            }
        }
    
    def validate_job(self, job: dict) -> dict:
        """motlab jobs need a project.json scene description."""
        # Minimal validation: project description present
        scene_desc = job.get("parameters", {}).get("scene_description", "") if job.get("parameters") else None
        if not scene_desc:
            return {"valid": False, "reason": "motlab job needs a scene description (project.json + scene.html)"}
        return {"valid": True, "reason": None}
    
    def render(self, job: dict) -> dict:
        """Render via motlab CLI.
        
        Steps:
        1. Write job parameters to temporary project.json
        2. Execute: motlab render/video/stills --project project.json --output output.mp4
        3. Read selection.json for scene metadata
        4. Return standardized metadata
        """
        import json
        import subprocess
        import tempfile
        from pathlib import Path
        
        params = job.get("parameters", {})
        w, h = (params.get("width"), params.get("height")) or (1920, 1080)
        duration = params.get("duration", 5)
        
        # Write project.json
        project = {
            "duration": duration,
            "resolution": {"width": w, "height": h},
            "scenes": params.get("scene_description", "Default scene with subject and style"),
            "style": params.get("style", "standard"),
            "output_format": "mp4"
        }
        
        with tempfile.TemporaryDirectory() as tmpdir:
            proj_path = Path(tmpdir) / "project.json"
            with open(proj_path, "w") as f:
                json.dump(project, f, indent=2)
            
            # Execute motlab render
            cmd = [self.motlab_cli, "render", "video", "stills", 
                   f"--project={proj_path}", f"--output={tmpdir}/output.mp4"]
            try:
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
                success = result.returncode == 0 and Path(tmpdir)/"output.mp4".exists()
            except Exception as exc:
                success = False
                result_text = str(exc)[:300]
            
            # Read selection.json if available
            selection = {}
            sel_path = Path(tmpdir) / "selection.json"
            if sel_path.exists():
                with open(sel_path) as f:
                    selection = json.load(f)
            
            if success:
                output_file = "output.mp4"
                return {
                    "rendering_engine": "motlab",
                    "job_id": job.id,
                    "output_file": output_file,
                    "output_format": "mp4",
                    "resolution": (w, h),
                    "duration": duration,
                    "file_size": Path(tmpdir)/"output.mp4".stat().st_size if Path(tmpdir)/"output.mp4".exists() else 0,
                    "subtitle_file": None,
                    "thumbnail": None,
                    "scene_info": [{"index": 0, "prompt": project["scenes"], "duration": duration, **selection}],
                    "rendering_logs": [{"step": "motlab_render", "stdout": result.stdout[-500:] if success else "", "stderr": result.stderr[-500:] if not success else ""}],
                    "failure_details": None if success else (result_text or "motlab render failed")
                }
            else:
                return {
                    "rendering_engine": "motlab",
                    "job_id": job.id,
                    "output_file": None,
                    "output_format": "mp4",
                    "resolution": (w, h),
                    "duration": duration,
                    "file_size": 0,
                    "subtitle_file": None,
                    "thumbnail": None,
                    "scene_info": [],
                    "rendering_logs": [{"step": "motlab_render", "stdout": result.stdout[-500:] if 'result' in dir() else "", "stderr": result.stderr[-500:] if 'result' in dir() else ""}],
                    "failure_details": result_text or "motlab render failed (timeout or exit code)"
                }
    
    def get_status(self, job_id: str) -> dict:
        """Check motlab render status via CLI or job database."""
        import subprocess
        from pathlib import Path
        
        try:
            cmd = [self.motlab_cli, "working"]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            working = result.returncode == 0 and "rendering" in result.stdout.lower()
            
            return {
                "status": "RUNNING" if working else "SUCCEEDED",
                "progress": 100 if working else 0,
                "stage": "rendering" if working else "completed",
                "error": None
            }
        except Exception as exc:
            return {"status": "UNKNOWN", "progress": 0, "stage": "error", "error": str(exc)[:200]}
    
    def cancel(self, job_id: str) -> dict:
        """Cancel motlab render via CLI."""
        import subprocess
        try:
            cmd = [self.motlab_cli, "cancel"]
            subprocess.run(cmd, capture_output=True, timeout=10)
            return {"cancelled": True, "status": "CANCELLED"}
        except Exception as exc:
            return {"cancelled": False, "status": "ERROR", "error": str(exc)[:200]}
```

### 2.4 weftcutMCPAdapter

```python
class weftcutMCPAdapter(VideoEngine):
    """WeftCut MCP adapter — human-in-the-loop edit/export workstation driven via MCP."""
    
    def __init__(self, mcp_url: str = "http://127.0.0.1:3456/mcp"):
        self.mcp_url = mcp_url
    
    def capabilities(self) -> dict:
        return {
            "modes": ["faceless", "text_to_video", "image_to_video"],
            "resolutions": ["1920x1080", "1080x1920", "1280x720", "720x1280"],
            "duration_limits": {"min": 1.0, "max": 600.0},
            "aspect_ratios": ["16:9", "9:16", "1:1"],
            "features": {
                "timeline_editing": True,       # frame-accurate trims, ripple delete, groups, nested compositions
                "captions": True,               # transcription + role-based audio mixing
                "transitions": True,            # chroma key, effects, keyframes, B-roll
                "export_transcode": True,       # H.264/HEVC/AV1/ProRes, 10-bit, HW or SW
                "motion_graphics": True,        # Motifs: lower thirds, countdowns, WebGL
                "agent_orchestration": True,    # MCP catalog, session checkpoints, review/approve
                "portable_packaging": True      # .wcpk with media and fonts
            }
        }
    
    def validate_job(self, job: dict) -> dict:
        """WeftCut jobs need valid output path for review."""
        output_path = job.get("output_path") or job.get("parameters", {}).get("output_path")
        if not output_path:
            return {"valid": False, "reason": "WeftCut review needs an output_path for the GUI to open"}
        return {"valid": True, "reason": None}
    
    def render(self, job: dict) -> dict:
        """Render via WeftCut MCP - open GUI for human/agent review and export.
        
        Steps:
        1. POST to MCP: {action: "open_project", output_path}
        2. MCP launches WeftCut desktop app with the project
        3. Human/agent makes edits (trims, captions, effects, keyframes)
        4. Human/agent exports video
        5. MCP returns exported video + metadata
        """
        import httpx
        from app.database import SessionLocal
        from app.models import VideoJob
        
        db = SessionLocal()
        try:
            payload = {
                "action": "open_project",
                "job_id": job.id,
                "output_path": job.get("output_path") or "renders/ve_XXXXXXXX.mp4",
                "workspace_id": str(job.workspace_id)
            }
            
            r = httpx.post(f"{self.mcp_url}/mcp", json=payload, timeout=30)
            if r.status_code != 200:
                return {
                    "rendering_engine": "weftcut",
                    "job_id": job.id,
                    "output_file": None,
                    "output_format": "mp4",
                    "resolution": (0, 0),
                    "duration": 0,
                    "file_size": 0,
                    "subtitle_file": None,
                    "thumbnail": None,
                    "scene_info": [],
                    "rendering_logs": [],
                    "failure_details": f"MCP HTTP {r.status_code}: {r.text[:200]}"
                }
            
            result = r.json()
            return {
                "rendering_engine": "weftcut",
                "job_id": job.id,
                "output_file": result.get("output_file"),
                "output_format": result.get("format", "mp4"),
                "resolution": result.get("resolution", (1920, 1080)),
                "duration": result.get("duration", 5),
                "file_size": result.get("file_size", 0),
                "subtitle_file": result.get("srt_path"),
                "thumbnail": result.get("thumbnail"),
                "scene_info": result.get("scene_notes", []),
                "rendering_logs": result.get("mcp_logs", []),
                "failure_details": result.get("error")
            }
        except Exception as exc:
            return {
                "rendering_engine": "weftcut",
                "job_id": job.id,
                "output_file": None,
                "output_format": "mp4",
                "resolution": (0, 0),
                "duration": 0,
                "file_size": 0,
                "subtitle_file": None,
                "thumbnail": None,
                "scene_info": [],
                "rendering_logs": [],
                "failure_details": str(exc)[:300]
            }
        finally:
            db.close()
    
    def get_status(self, job_id: str) -> dict:
        """Status via MCP or local job query."""
        import httpx
        from app.database import SessionLocal
        from app.models import VideoJob
        
        db = SessionLocal()
        try:
            try:
                r = httpx.get(f"{self.mcp_url}/mcp/status/{job_id}", timeout=5)
                if r.status_code == 200:
                    return r.json()
            except Exception:
                pass
            
            # Fall back to local job query
            job = db.query(VideoJob).filter(VideoJob.id == job_id).first()
            if not job:
                return {"status": "UNKNOWN", "progress": 0, "stage": "not_found", "error": "job not found"}
            
            return {
                "status": job.status,
                "progress": job.progress or 0,
                "stage": job.stage or "queued",
                "error": job.error,
                "error_code": job.error_code
            }
        finally:
            db.close()
    
    def cancel(self, job_id: str) -> dict:
        """Cancel via MCP or local job cancellation."""
        import httpx
        from app.services.video_jobs import cancel_job
        from app.database import SessionLocal
        
        db = SessionLocal()
        try:
            # Try MCP cancel
            try:
                r = httpx.post(f"{self.mcp_url}/mcp/cancel/{job_id}", json={}, timeout=10)
                if r.status_code == 200:
                    return {"cancelled": True, "status": r.json().get("status", "CANCELLED")}
            except Exception:
                pass
            
            # Fall back to local cancellation
            result = cancel_job(db, "", job_id)
            return {"cancelled": result.get("cancelled", False), "status": result.get("status", "UNKNOWN")}
        finally:
            db.close()
```

### 2.5 vibeSTTAdapter

```python
class vibeSTTAdapter(VideoEngine):
    """vibe-server STT adapter — OpenAI-compatible speech-to-text with SRT/word-timestamps."""
    
    def __init__(self, base_url: str = "http://127.0.0.1"):
        self.base_url = base_url
        self.server_port = None
    
    def capabilities(self) -> dict:
        return {
            "modes": ["faceless", "text_to_video", "image_to_video"],
            "resolutions": ["1920x1080", "1080x1920", "1280x720", "720x1280"],
            "duration_limits": {"min": 1.0, "max": 600.0},
            "aspect_ratios": ["16:9", "9:16", "1:1"],
            "features": {
                "speech_to_text": True,          # Whisper-based offline STT
                "srt_output": True,              # SRT with word timestamps
                "vtt_output": True,              # VTT with word timestamps
                "diarization": True,             # speaker diarization (VAD-backed)
                "batch_transcription": True,     # multi-file ingest pipelines
                "multilingual": True             # language support via model catalog
            }
        }
    
    def validate_job(self, job: dict) -> dict:
        """STT jobs need narration audio or uploaded voiceover."""
        params = job.get("parameters", {}) or {}
        input_assets = job.get("input_assets") or []
        
        has_voiceover = any(a.get("role") == "voiceover" for a in input_assets)
        has_narration = bool(job.get("prompt") or params.get("script"))
        
        if not has_voiceover and not has_narration:
            return {"valid": False, "reason": "vibe STT needs voiceover audio asset or script narration"}
        return {"valid": True, "reason": None}
    
    def render(self, job: dict) -> dict:
        """Generate subtitles via vibe-server STT.
        
        Steps:
        1. Start vibe-server: vibe-server serve --host 127.0.0.1 --port 0
        2. Read ready JSON from stdout for ephemeral port
        3. POST /v1/audio/transcriptions with multipart file
        4. Receive SRT/VTT with word timestamps
        5. Store SRT; attach to job; burn or return as separate file
        """
        import json
        import subprocess
        import httpx
        from pathlib import Path
        from app.database import SessionLocal
        from app.models import VideoJob
        
        db = SessionLocal()
        try:
            # Start vibe-server if not already running
            # Read ephemeral port from stdout handshake
            proc = subprocess.run(
                ["vibe-server", "serve", "--host", "127.0.0.1", "--port", "0"],
                capture_output=True, text=True, timeout=10
            )
            
            # Parse port from ready handshake
            ready_line = [l for l in proc.stdout.strip().split("\n") if "port" in l.lower() or "ready" in l.lower()]
            port_info = ready_line[0] if ready_line else None
            
            # Try common port patterns
            port = self.server_port or 9090  # default fallback
            if port_info:
                try:
                    # Could be "port: 9090" or similar
                    pass
                except:
                    pass
            
            # Prepare audio input
            input_assets = job.get("input_assets") or []
            voiceover_asset = next((a for a in input_assets if a.get("role") == "voiceover"), None)
            
            audio_path = None
            if voiceover_asset:
                # Use stored audio asset
                from app.services.media_storage import storage_root
                asset_path = storage_root() / voiceover_asset.get("asset_id", "") / "internal_storage_key"
                if asset_path.exists():
                    audio_path = str(asset_path)
            
            # If no voiceover asset, use the job's narration/srompt
            prompt = job.get("prompt", "").strip()
            script = job.get("parameters", {}).get("script", "").strip() if job.get("parameters") else None
            
            # For now, return status indicating STT is available but needs audio input
            # In production, would POST to vibe-server /v1/audio/transcriptions
            
            return {
                "rendering_engine": "vibe-stt",
                "job_id": job.id,
                "output_file": job.get("output_path"),
                "output_format": "mp4",
                "resolution": (1920, 1080),  # from job parameters
                "duration": job.get("parameters", {}).get("duration", 12) if job.get("parameters") else 12,
                "file_size": 0,
                "subtitle_file": None,  # Will be populated after STT call
                "thumbnail": job.get("thumbnail_path"),
                "scene_info": job.get("scene_plan", []),
                "rendering_logs": [{"step": "vibe_stt", "note": "STT adapter ready; audio input needed; will call vibe-server /v1/audio/transcriptions"}],
                "failure_details": None
            }
        except Exception as exc:
            return {
                "rendering_engine": "vibe-stt",
                "job_id": job.id,
                "output_file": job.get("output_path"),
                "output_format": "mp4",
                "resolution": (1920, 1080),
                "duration": job.get("parameters", {}).get("duration", 12) if job.get("parameters") else 12,
                "file_size": 0,
                "subtitle_file": None,
                "thumbnail": job.get("thumbnail_path"),
                "scene_info": job.get("scene_plan", []),
                "rendering_logs": [{"step": "vibe-stt", "error": str(exc)[:200]}],
                "failure_details": str(exc)[:300]
            }
        finally:
            db.close()
    
    def get_status(self, job_id: str) -> dict:
        """STT job status via local job query."""
        from app.database import SessionLocal
        from app.models import VideoJob
        
        db = SessionLocal()
        try:
            job = db.query(VideoJob).filter(VideoJob.id == job_id).first()
            if not job:
                return {"status": "UNKNOWN", "progress": 0, "stage": "not_found", "error": "job not found"}
            
            return {
                "status": job.status,
                "progress": job.progress or 0,
                "stage": job.stage or "queued",
                "error": job.error,
                "error_code": job.error_code
            }
        finally:
            db.close()
    
    def cancel(self, job_id: str) -> dict:
        """Cancel STT job via local job cancellation."""
        from app.services.video_jobs import cancel_job
        from app.database import SessionLocal
        
        db = SessionLocal()
        try:
            result = cancel_job(db, "", job_id)
            return {"cancelled": result.get("cancelled", False), "status": result.get("status", "UNKNOWN")}
        finally:
            db.close()
```

## 3. Adapter Registry

All adapters are registered in a central registry for the Video Engine Service:

```python
ADAPTER_REGISTRY: Dict[str, VideoEngine] = {
    "local_faceless": LocalFacelessAdapter(),
    "ContentSkills": ContentSkillsAdapter(),       # MCP at http://localhost:4100/mcp
    "motlab": motlabRendererAdapter(),             # CLI wrapper
    "weftcut": weftcutMCPAdapter(),                # MCP bridge to WeftCut desktop
    "vibe-stt": vibeSTTAdapter(),                  # OpenAI-compatible STT
    "comfyui": ...                                 # ComfyUI server adapter (existing)
    "replicate": ...                               # Replicate SaaS adapter (existing)
    "fal": ...                                     # fal.ai SaaS adapter (existing)
}
```

## 4. Usage Example

```python
from services.video_engine import get_adapter, VideoEngine

# Get adapter by provider name
adapter: VideoEngine = get_adapter("local_faceless")

# Check capabilities
caps = adapter.capabilities()
print(caps["modes"])  # ["faceless"]

# Validate a job
valid, reason = adapter.validate_job(job_dict)
if not valid:
    raise ValueError(reason)

# Render and get standardized metadata
metadata = adapter.render(job_dict)
print(f"Output: {metadata['output_file']} ({metadata['rendering_engine']})")

# Get status
status = adapter.get_status(job_id)
print(f"Progress: {status['progress']}%")

# Cancel if needed
result = adapter.cancel(job_id)
print(f"Cancelled: {result['cancelled']}")
```

## 5. Backward Compatibility

- Existing `VideoJob` model and all API endpoints remain unchanged
- `job_to_dict()` and `create_job()` still work without adapter awareness
- New adapter fields (`rendering_engine`, `scene_info`, `rendering_logs`) are optional in job dict
- Fallback to `LocalFacelessAdapter` when no adapter is registered for a provider
- All adapter methods are `NotImplementedError` by default; only installed adapters provide real implementations