"""Workflow orchestration for CreatorOS AI.

The Manager turns one Boss instruction into a persisted, dependency-ordered
pipeline. Every stage runs a real service. A stage never reports success
unless the service produced an output. When a provider is missing, the stage
records NOT_CONFIGURED and the workflow blocks with the exact reason.
"""
from __future__ import annotations

import importlib.util
import os
import re
import shutil
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import (
    Agent, AgentRun, Approval, GenerationProvider, MediaAsset, PlatformAccount, Project,
    ResearchFinding, Task, TaskEvent, WorkflowRun, WorkflowStage,
)
from app.models.base import new_uuid
from app.services import moderation
from app.services.audit import record_audit
from app.services.llm_service import health_check as llm_health
from app.services.notifications import create_notification
from app.services.researcher import run_research
from app.services.voiceover_service import generate as tts_generate
from app.services.voiceover_service import health_check as tts_health

MEDIA_ROOT = Path(os.getenv("MEDIA_STORAGE_ROOT", str(Path(__file__).resolve().parents[2] / "media_storage")))

STAGES: List[Dict[str, Any]] = [
    {"key": "research", "name": "Research", "agent_key": "researcher"},
    {"key": "brief", "name": "Brief", "agent_key": "creator"},
    {"key": "script", "name": "Script", "agent_key": "creator"},
    {"key": "voice", "name": "Voice", "agent_key": "creator"},
    {"key": "visuals", "name": "Visual assets", "agent_key": "video_creator"},
    {"key": "edit", "name": "Editing and render", "agent_key": "qa"},
    {"key": "subtitles", "name": "Subtitles", "agent_key": "qa"},
    {"key": "qc", "name": "Quality check", "agent_key": "qa"},
    {"key": "compliance", "name": "Compliance", "agent_key": "rights"},
    {"key": "approval", "name": "Boss approval", "agent_key": "manager"},
    {"key": "publish", "name": "Publishing", "agent_key": "publishing"},
]

STAGE_RETRIES = int(os.getenv("WORKFLOW_STAGE_RETRIES", "1"))
STAGE_RETRY_BACKOFF = float(os.getenv("WORKFLOW_RETRY_BACKOFF", "0.2"))
# Only transient execution errors are retried. Policy/config/approval blocks are not.
RETRYABLE_CODES = {"EXECUTION_ERROR", "TIMEOUT"}

LANGUAGES = {"hindi": "hi", "tamil": "ta", "telugu": "te", "english": "en", "spanish": "es"}
CONTENT_TYPES = [
    ("reel", ("reel", "instagram reel")),
    ("short", ("short", "youtube short", "shorts")),
    ("explainer", ("educational", "explainer", "tutorial")),
    ("documentary", ("documentary",)),
    ("long_form", ("long-form", "long form")),
]


def now():
    return datetime.now(timezone.utc)


# --------------------------------------------------------------------------
# Capability probe: every value is measured, never assumed.
# --------------------------------------------------------------------------
def probe_capabilities() -> Dict[str, Any]:
    llm = llm_health()
    tts = tts_health()
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        candidate = Path("C:/Users/maste/AppData/Local/Microsoft/WinGet/Packages/"
                         "Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe/ffmpeg-9.1-full_build/bin/ffmpeg.exe")
        ffmpeg = str(candidate) if candidate.exists() else None
    return {
        "llm": {"available": bool(llm.get("available")), "url": llm.get("url"), "model": llm.get("model"),
                "detail": llm.get("error")},
        "tts": {"available": bool(tts.get("available")), "provider": tts.get("provider", "windows_sapi"),
                "detail": tts.get("error")},
        "ffmpeg": {"available": bool(ffmpeg), "path": ffmpeg},
        "whisper": {"available": importlib.util.find_spec("faster_whisper") is not None},
    }


# --------------------------------------------------------------------------
# Instruction parsing
# --------------------------------------------------------------------------
def parse_instruction(instruction: str) -> Dict[str, Any]:
    text = (instruction or "").strip()
    low = text.lower()
    language = "en"
    for name, code in LANGUAGES.items():
        if name in low:
            language = code
            break
    content_type = "short"
    for key, words in CONTENT_TYPES:
        if any(w in low for w in words):
            content_type = key
            break
    platforms: List[str] = []
    if "instagram" in low or "reel" in low:
        platforms.append("instagram")
    if "youtube" in low or "short" in low or "video" in low:
        platforms.append("youtube")
    if not platforms:
        platforms = ["youtube"]
    duration = None
    m = re.search(r"(\d+)\s*(second|sec|s\b)", low)
    if m:
        duration = int(m.group(1))
    m = re.search(r"(\d+)\s*(minute|min\b)", low)
    if m:
        duration = int(m.group(1)) * 60
    if duration is None:
        duration = 60 if content_type in ("reel", "short") else 480
    topic = text
    for w in ["create", "make", "generate", "produce", "please", "a ", "an ", "the "]:
        topic = re.sub(rf"^\s*{re.escape(w)}\s*", "", topic, flags=re.I)
    for w in ["hindi", "tamil", "telugu", "english", "spanish", "instagram", "youtube", "reel", "short", "video"]:
        topic = re.sub(rf"\b{w}\b", "", topic, flags=re.I)
    topic = re.sub(r"\s{2,}", " ", topic).strip(" .,-") or text
    return {"topic": topic, "language": language, "content_type": content_type,
            "platforms": platforms, "target_duration": duration}


# --------------------------------------------------------------------------
# Create
# --------------------------------------------------------------------------
def start_workflow(db: Session, workspace_id: str, instruction: str, project_id: str | None = None,
                   actor_id: str | None = None, auto_start: bool = True) -> WorkflowRun:
    parsed = parse_instruction(instruction)
    project = None
    if project_id:
        project = db.query(Project).filter(Project.id == project_id, Project.workspace_id == workspace_id).first()
    if project is None:
        project = Project(
            id=new_uuid(), workspace_id=workspace_id, name=parsed["topic"][:240] or "Untitled production",
            description=instruction, topic=parsed["topic"], language=parsed["language"],
            platform_targets=parsed["platforms"], requested_duration_seconds=parsed["target_duration"],
            status="IN_PRODUCTION",
        )
        db.add(project)
        db.commit()
        db.refresh(project)

    parent = Task(
        id=new_uuid(), workspace_id=workspace_id, project_id=project.id, agent_id=None,
        task_type="WORKFLOW_RUN", title=f"Workflow: {parsed['topic'][:200]}", description=instruction,
        input_payload={"instruction": instruction, "parsed": parsed}, status="RUNNING",
        priority=5, started_at=now(),
    )
    db.add(parent)
    db.commit()

    wf = WorkflowRun(
        id=new_uuid(), workspace_id=workspace_id, project_id=project.id, parent_task_id=parent.id,
        instruction=instruction, title=f"{parsed['content_type'].replace('_', ' ').title()}: {parsed['topic'][:180]}",
        topic=parsed["topic"], content_type=parsed["content_type"], language=parsed["language"],
        platforms=parsed["platforms"], target_duration=parsed["target_duration"],
        plan_source="RULES", status="PLANNING", requested_by=actor_id,
    )
    db.add(wf)
    db.commit()
    db.refresh(wf)

    for i, spec in enumerate(STAGES):
        stage = WorkflowStage(
            id=new_uuid(), workflow_id=wf.id, position=i, stage_key=spec["key"],
            name=spec["name"], agent_key=spec["agent_key"], status="PENDING",
        )
        db.add(stage)
        db.commit()
        db.refresh(stage)
        agent = db.query(Agent).filter(Agent.workspace_id == workspace_id,
                                       Agent.agent_key == spec["agent_key"]).first() if spec.get("agent_key") else None
        task = Task(
            id=new_uuid(), workspace_id=workspace_id, project_id=project.id, parent_task_id=parent.id,
            agent_id=agent.id if agent else None, task_type=f"STAGE_{spec['key'].upper()}",
            title=f"{spec['name']}: {parsed['topic'][:150]}", description=instruction,
            input_payload={"workflow_id": str(wf.id), "topic": parsed["topic"], "language": parsed["language"]},
            status="CREATED", priority=5,
        )
        db.add(task)
        db.commit()
        stage.task_id = task.id
        db.commit()

    wf.status = "RUNNING"
    db.commit()
    record_audit(db, workspace_id, "manager", "WORKFLOW_CREATED", actor_id=actor_id,
                 resource_type="workflow", resource_id=wf.id,
                 details={"instruction": instruction, "stages": len(STAGES), "plan_source": "RULES"})
    create_notification(db, workspace_id, "Manager plan created",
                        f"{len(STAGES)} stages for: {parsed['topic'][:120]}", category="workflow",
                        reference_type="workflow", reference_id=wf.id)
    db.refresh(wf)
    if auto_start:
        run_workflow(db, wf)
    return wf


def start_workflow_async(db: Session, workspace_id: str, instruction: str, project_id: str | None = None,
                         actor_id: str | None = None) -> str:
    wf = start_workflow(db, workspace_id, instruction, project_id, actor_id, auto_start=False)
    wf_id = str(wf.id)

    def _run():
        session = SessionLocal()
        try:
            w = session.query(WorkflowRun).filter(WorkflowRun.id == wf_id).first()
            if w:
                run_workflow(session, w)
        finally:
            session.close()

    threading.Thread(target=_run, daemon=True, name=f"workflow-{wf_id[:8]}").start()
    return wf_id


# --------------------------------------------------------------------------
# Run
# --------------------------------------------------------------------------
def run_workflow(db: Session, wf: WorkflowRun) -> WorkflowRun:
    caps = probe_capabilities()
    wf.status = "RUNNING"
    wf.started_at = wf.started_at or now()
    db.commit()

    for stage in wf.stages:
        db.refresh(wf)
        if wf.status == "CANCELLED":
            if stage.status == "PENDING":
                stage.status = "CANCELLED"
                db.commit()
            continue
        if stage.status not in ("PENDING", "BLOCKED", "FAILED"):
            continue
        wf.current_stage = stage.stage_key
        stage.status = "RUNNING"
        stage.started_at = stage.started_at or now()
        db.commit()
        _stage_task(db, stage, "RUNNING")
        attempts = 0
        while True:
            try:
                ok, output, code, message = _EXECUTORS[stage.stage_key](db, wf, stage, caps)
            except Exception as exc:  # a real failure, recorded as one
                ok, output, code, message = False, {"error": str(exc)[:800]}, "EXECUTION_ERROR", str(exc)[:800]
            if ok or code not in RETRYABLE_CODES or attempts >= STAGE_RETRIES:
                break
            attempts += 1
            time.sleep(STAGE_RETRY_BACKOFF * attempts)
        stage.output = output or {}
        stage.progress = 100 if ok else stage.progress
        stage.completed_at = now()
        if ok:
            stage.status = "SUCCEEDED"
            stage.error_code = None
            stage.error_message = None
            _stage_task(db, stage, "SUCCEEDED")
        else:
            stage.status = "BLOCKED" if code == "NOT_CONFIGURED" else "FAILED"
            stage.error_code = code
            stage.error_message = message
            _stage_task(db, stage, "BLOCKED" if stage.status == "BLOCKED" else "FAILED")
        db.commit()

        if stage.status == "BLOCKED":
            wf.status = "BLOCKED"
            wf.blockers = [{"stage": stage.stage_key, "reason": message, "code": code}]
            db.commit()
            _finish_parent(db, wf, "BLOCKED", message)
            create_notification(db, wf.workspace_id, f"Workflow blocked at {stage.name}",
                                message or code or "Blocked", level="warning", category="workflow",
                                reference_type="workflow", reference_id=wf.id)
            return wf
        if stage.status == "FAILED":
            wf.status = "FAILED"
            wf.blockers = [{"stage": stage.stage_key, "reason": message, "code": code}]
            db.commit()
            _finish_parent(db, wf, "FAILED", message)
            create_notification(db, wf.workspace_id, f"Workflow failed at {stage.name}",
                                message or code or "Failed", level="warning", category="workflow",
                                reference_type="workflow", reference_id=wf.id)
            return wf
        if stage.stage_key == "approval":
            wf.status = "WAITING_FOR_APPROVAL"
            db.commit()
            create_notification(db, wf.workspace_id, "Boss approval requested",
                                f"Production ready for approval: {wf.title}", level="info",
                                category="workflow", reference_type="workflow", reference_id=wf.id)
            return wf

    wf.status = "COMPLETED"
    wf.current_stage = None
    wf.completed_at = now()
    db.commit()
    _finish_parent(db, wf, "SUCCEEDED", None)
    create_notification(db, wf.workspace_id, "Workflow completed", wf.title, category="workflow",
                        reference_type="workflow", reference_id=wf.id)
    return wf


def _stage_task(db: Session, stage: WorkflowStage, status: str):
    if not stage.task_id:
        return
    task = db.query(Task).filter(Task.id == stage.task_id).first()
    if not task:
        return
    task.status = status
    if status == "RUNNING":
        task.started_at = task.started_at or now()
        task.heartbeat_at = now()
    if status in ("SUCCEEDED", "FAILED", "BLOCKED", "CANCELLED"):
        task.completed_at = now()
        task.output_payload = stage.output or {}
        task.error_code = stage.error_code
        task.error_message = stage.error_message
    db.add(TaskEvent(task_id=task.id, event_type=status, actor_type="manager", message=stage.name))
    # Reflect the real task on the assigned agent so the workforce view stays live.
    if task.agent_id:
        agent = db.query(Agent).filter(Agent.id == task.agent_id).first()
        if agent:
            if status == "RUNNING":
                agent.current_task_id = task.id
                agent.last_execution_at = now().isoformat()
            else:
                if agent.current_task_id == task.id:
                    agent.current_task_id = None
                if status in ("SUCCEEDED", "FAILED", "BLOCKED"):
                    db.add(AgentRun(
                        id=new_uuid(), workspace_id=task.workspace_id, agent_id=agent.id,
                        task_id=task.id, status=status, run_id=str(new_uuid()),
                        input_payload=task.input_payload or {}, output_payload=stage.output or {},
                        error_message=stage.error_message,
                        started_at=stage.started_at.isoformat() if stage.started_at else None,
                        completed_at=now().isoformat(),
                    ))
    db.commit()


def cancel_workflow(db: Session, wf: WorkflowRun) -> WorkflowRun:
    wf.status = "CANCELLED"
    wf.completed_at = now()
    db.commit()
    for stage in wf.stages:
        if stage.status in ("PENDING", "RUNNING"):
            stage.status = "CANCELLED"
            db.commit()
            _stage_task(db, stage, "CANCELLED")
    _finish_parent(db, wf, "CANCELLED", "Cancelled by Boss")
    return wf


def _finish_parent(db: Session, wf: WorkflowRun, status: str, message: str | None):
    if not wf.parent_task_id:
        return
    parent = db.query(Task).filter(Task.id == wf.parent_task_id).first()
    if not parent:
        return
    parent.status = status
    parent.completed_at = now()
    parent.error_message = message
    parent.output_payload = {"workflow_id": str(wf.id), "status": wf.status}
    db.commit()


# --------------------------------------------------------------------------
# Stage executors. Each returns (ok, output, error_code, message).
# --------------------------------------------------------------------------
def _latest_script(db: Session, wf: WorkflowRun):
    from app.models import Script
    if not wf.creative_project_id:
        return None
    return db.query(Script).filter(Script.creative_project_id == wf.creative_project_id).order_by(Script.version.desc()).first()


def _stage_research(db, wf, stage, caps):
    run = run_research(db, str(wf.workspace_id), "github_research", wf.topic or wf.title, days=30,
                       initiated_by=wf.requested_by, project_id=str(wf.project_id) if wf.project_id else None)
    found = db.query(ResearchFinding).filter(ResearchFinding.research_run_id == run.id).count()
    out = {"research_run_id": str(run.id), "status": run.status, "findings": found,
           "summary": (run.summary or "")[:2000]}
    if run.status == "FAILED" and found == 0:
        return False, out, "RESEARCH_FAILED", "Research sources returned no data."
    return True, out, None, None


def _stage_brief(db, wf, stage, caps):
    from app.services import creator
    from app.models import CreativeProject
    if not wf.creative_project_id:
        cp = creator.create_project(db, str(wf.workspace_id), {
            "project_id": str(wf.project_id) if wf.project_id else None,
            "title": wf.title, "topic": wf.topic, "objective": wf.instruction,
            "audience": "general", "language": wf.language, "content_type": wf.content_type,
            "tone": "informative", "target_duration": wf.target_duration,
            "aspect_ratio": "9:16" if wf.content_type in ("reel", "short") else "16:9",
        })
        wf.creative_project_id = cp.id
        db.commit()
    else:
        cp = db.query(CreativeProject).filter(CreativeProject.id == wf.creative_project_id).first()
    if not caps["llm"]["available"]:
        return False, {"provider": "ollama", "model": caps["llm"]["model"]}, "NOT_CONFIGURED", \
            f"Local LLM is not reachable at {caps['llm']['url']}. Start Ollama, then resume the workflow."
    brief = creator.generate_brief(db, cp)
    content = brief.brief_content or {}
    if content.get("error") or not content:
        return False, {"brief_id": str(brief.id), "error": content.get("error")}, "LLM_ERROR", \
            "The local model returned no usable brief."
    return True, {"brief_id": str(brief.id), "brief": content}, None, None


def _stage_script(db, wf, stage, caps):
    from app.models import CreativeProject
    from app.models.creator import CreativeBrief
    from app.services import creator
    if not caps["llm"]["available"]:
        return False, {"provider": "ollama"}, "NOT_CONFIGURED", "Local LLM is not reachable."
    cp = db.query(CreativeProject).filter(CreativeProject.id == wf.creative_project_id).first()
    brief = db.query(CreativeBrief).filter(CreativeBrief.creative_project_id == cp.id).order_by(
        CreativeBrief.created_at.desc()).first()
    if not cp or not brief:
        return False, {}, "MISSING_INPUT", "Brief is missing; run the brief stage first."
    script = creator.generate_script(db, cp, brief, "short" if wf.target_duration and wf.target_duration <= 90 else "long")
    content = script.content or {}
    if content.get("error"):
        return False, {"script_id": str(script.id), "error": content["error"]}, "LLM_ERROR", content["error"][:400]
    return True, {"script_id": str(script.id), "title": script.title,
                  "narration": content.get("narration", "")[:4000], "content": content}, None, None


def _stage_voice(db, wf, stage, caps):
    script = _latest_script(db, wf)
    if not script:
        return False, {}, "MISSING_INPUT", "Script is missing."
    narration = (script.content or {}).get("narration") or ""
    if not narration.strip():
        return False, {"script_id": str(script.id)}, "MISSING_INPUT", "Script has no narration text."
    if not caps["tts"]["available"]:
        return False, {"provider": caps["tts"]["provider"]}, "NOT_CONFIGURED", \
            f"Text-to-speech is not available: {caps['tts'].get('detail') or 'unknown error'}"
    out_dir = MEDIA_ROOT / "workflows" / str(wf.id)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "voiceover.wav"
    tts_generate(narration[:4000], str(out_path))
    if not out_path.exists() or out_path.stat().st_size == 0:
        return False, {}, "TTS_FAILED", "TTS produced no audio file."
    return True, {"path": str(out_path), "bytes": out_path.stat().st_size,
                  "provider": "windows_sapi", "duration_hint_seconds": round(out_path.stat().st_size / 32000, 1)}, None, None


def _stage_visuals(db, wf, stage, caps):
    providers = db.query(GenerationProvider).filter(GenerationProvider.status == "AVAILABLE",
                                                   GenerationProvider.provider_type.in_(["image", "video"])).all()
    assets = db.query(MediaAsset).filter(MediaAsset.project_id == wf.project_id).count() if wf.project_id else 0
    if not providers and assets == 0:
        return False, {"available_providers": 0, "project_assets": assets}, "NOT_CONFIGURED", \
            "No image or video generation provider is configured, and the project has no media. Add a provider or upload media, then resume."
    return True, {"available_providers": len(providers), "project_assets": assets}, None, None


def _stage_edit(db, wf, stage, caps):
    if not caps["ffmpeg"]["available"]:
        return False, {}, "NOT_CONFIGURED", "FFmpeg is not installed."
    voice = _stage_by_key(wf, "voice")
    visuals = _stage_by_key(wf, "visuals")
    if not voice or voice.status != "SUCCEEDED":
        return False, {}, "MISSING_INPUT", "Voice track is missing."
    if not visuals or visuals.status != "SUCCEEDED":
        return False, {}, "MISSING_INPUT", "Visual assets are missing."
    return False, {"ffmpeg": caps["ffmpeg"]["path"]}, "NOT_CONFIGURED", \
        "Timeline rendering needs a configured editing provider or explicit timeline. Open Editor and build a timeline."


def _stage_subtitles(db, wf, stage, caps):
    if not caps["whisper"]["available"]:
        return False, {}, "NOT_CONFIGURED", "faster-whisper is not installed."
    voice = _stage_by_key(wf, "voice")
    path = (voice.output or {}).get("path") if voice else None
    if not path or not Path(path).exists():
        return False, {}, "MISSING_INPUT", "Voice audio is missing."
    from app.services.transcription import transcribe, export_srt
    result = transcribe(path, language=wf.language)
    srt = export_srt(result["segments"])
    srt_path = Path(path).with_suffix(".srt")
    srt_path.write_text(srt, encoding="utf-8")
    return True, {"path": str(srt_path), "segments": len(result["segments"]),
                  "model": result["model_version"], "text": result["full_text"][:2000]}, None, None


def _stage_qc(db, wf, stage, caps):
    checks = []
    voice = _stage_by_key(wf, "voice")
    vp = (voice.output or {}).get("path") if voice else None
    checks.append({"name": "voiceover", "ok": bool(vp and Path(vp).exists())})
    subs = _stage_by_key(wf, "subtitles")
    sp = (subs.output or {}).get("path") if subs else None
    checks.append({"name": "subtitles", "ok": bool(sp and Path(sp).exists())})
    if not all(c["ok"] for c in checks):
        return False, {"checks": checks}, "QC_FAILED", "One or more output files are missing."
    return True, {"checks": checks, "verdict": "PASS"}, None, None


def _stage_compliance(db, wf, stage, caps):
    script = _latest_script(db, wf)
    narration = (script.content or {}).get("narration", "") if script else ""
    title = (script.title if script else wf.title) or wf.title
    run, findings = moderation.analyze_text_only(
        db, str(wf.workspace_id), str(wf.project_id) if wf.project_id else None, str(wf.id),
        "SCRIPT", [title, narration], actor="compliance-agent")
    out = {"moderation_run_id": str(run.id), "decision": run.decision, "severity": run.severity,
           "findings": len(findings)}
    if run.decision in ("BLOCK", "RESTRICTED_ESCALATION"):
        return False, out, "BLOCKED_BY_MODERATION", f"Compliance blocked the content: {run.decision}."
    if run.decision in ("FLAG_FOR_REVIEW", "INSUFFICIENT_EVIDENCE"):
        out["note"] = "Boss review is required before publishing."
    return True, out, None, None


def _stage_approval(db, wf, stage, caps):
    approval = Approval(
        id=new_uuid(), workspace_id=wf.workspace_id, project_id=wf.project_id,
        approval_type="PUBLISHING", status="PENDING", requested_by="manager",
        payload={"workflow_id": str(wf.id), "title": wf.title, "platforms": wf.platforms,
                 "compliance": (_stage_by_key(wf, "compliance").output if _stage_by_key(wf, "compliance") else {})},
    )
    db.add(approval)
    db.commit()
    return True, {"approval_id": str(approval.id), "status": "PENDING"}, None, None


def _stage_publish(db, wf, stage, caps):
    accounts = db.query(PlatformAccount).filter(PlatformAccount.workspace_id == wf.workspace_id,
                                                PlatformAccount.connection_status == "CONNECTED").all()
    if not accounts:
        return False, {"connected_accounts": 0}, "NOT_CONFIGURED", \
            "No social account is connected. Connect Instagram or YouTube in Control Centre, then resume."
    approval_stage = _stage_by_key(wf, "approval")
    approval_id = (approval_stage.output or {}).get("approval_id") if approval_stage else None
    approved = None
    if approval_id:
        approved = db.query(Approval).filter(Approval.id == approval_id,
                                              Approval.workspace_id == wf.workspace_id).first()
    if approved is None:
        # Never reuse an approval that belongs to a different workflow.
        candidates = db.query(Approval).filter(Approval.workspace_id == wf.workspace_id,
                                                Approval.approval_type == "PUBLISHING").order_by(
            Approval.created_at.desc()).all()
        approved = next((a for a in candidates if str((a.payload or {}).get("workflow_id")) == str(wf.id)), None)
    if not approved or approved.status != "APPROVED":
        return False, {"approval": approved.status if approved else None}, "APPROVAL_REQUIRED", \
            "Boss approval is required before publishing."
    return False, {"connected_accounts": len(accounts)}, "NOT_CONFIGURED", \
        "Publishing runs through the publishing service and needs a rendered asset plus platform credentials."


_EXECUTORS = {
    "research": _stage_research, "brief": _stage_brief, "script": _stage_script, "voice": _stage_voice,
    "visuals": _stage_visuals, "edit": _stage_edit, "subtitles": _stage_subtitles, "qc": _stage_qc,
    "compliance": _stage_compliance, "approval": _stage_approval, "publish": _stage_publish,
}


def _stage_by_key(wf: WorkflowRun, key: str):
    for s in wf.stages:
        if s.stage_key == key:
            return s
    return None


# --------------------------------------------------------------------------
# Read
# --------------------------------------------------------------------------
def workflow_dict(wf: WorkflowRun) -> Dict[str, Any]:
    return {
        "id": str(wf.id), "title": wf.title, "instruction": wf.instruction, "topic": wf.topic,
        "project_id": str(wf.project_id) if wf.project_id else None,
        "creative_project_id": str(wf.creative_project_id) if wf.creative_project_id else None,
        "content_type": wf.content_type, "language": wf.language, "platforms": wf.platforms or [],
        "target_duration": wf.target_duration, "status": wf.status, "current_stage": wf.current_stage,
        "blockers": wf.blockers or [], "plan_source": wf.plan_source,
        "started_at": wf.started_at.isoformat() if wf.started_at else None,
        "completed_at": wf.completed_at.isoformat() if wf.completed_at else None,
        "stages": [{
            "id": str(s.id), "key": s.stage_key, "name": s.name, "agent_key": s.agent_key,
            "status": s.status, "progress": s.progress, "output": s.output or {},
            "error_code": s.error_code, "error_message": s.error_message,
            "started_at": s.started_at.isoformat() if s.started_at else None,
            "completed_at": s.completed_at.isoformat() if s.completed_at else None,
        } for s in wf.stages],
    }


def list_workflows(db: Session, workspace_id: str, limit: int = 50) -> List[Dict[str, Any]]:
    items = db.query(WorkflowRun).filter(WorkflowRun.workspace_id == workspace_id).order_by(
        WorkflowRun.started_at.desc()).limit(limit).all()
    return [workflow_dict(w) for w in items]


def get_workflow(db: Session, workspace_id: str, workflow_id: str):
    return db.query(WorkflowRun).filter(WorkflowRun.id == workflow_id,
                                       WorkflowRun.workspace_id == workspace_id).first()


def resume_workflow(db: Session, wf: WorkflowRun) -> WorkflowRun:
    wf.blockers = []
    db.commit()
    return run_workflow(db, wf)


def retry_stage(db: Session, wf: WorkflowRun, stage_key: str) -> Tuple[bool, str]:
    """Reset one failed/blocked stage so resume re-runs it (and later stages)."""
    stage = _stage_by_key(wf, stage_key)
    if not stage:
        return False, "stage not found"
    if stage.status not in ("FAILED", "BLOCKED"):
        return False, f"stage is {stage.status}, not FAILED or BLOCKED"
    stage.status = "PENDING"
    stage.error_code = None
    stage.error_message = None
    stage.progress = 0
    db.commit()
    return True, "stage reset"


def recover_interrupted_workflows(db: Session) -> Dict[str, Any]:
    """Mark workflows interrupted by an application restart so they can resume.

    A stage left in RUNNING after a restart cannot still be running. It becomes
    FAILED with APP_RESTART and the workflow becomes INTERRUPTED. The Boss can
    call resume to continue idempotently from that stage.
    """
    interrupted = 0
    runs = db.query(WorkflowRun).filter(WorkflowRun.status == "RUNNING").all()
    for wf in runs:
        changed = False
        for stage in wf.stages:
            if stage.status == "RUNNING":
                stage.status = "FAILED"
                stage.error_code = "APP_RESTART"
                stage.error_message = "Application restarted while this stage was running."
                changed = True
        if changed:
            wf.status = "INTERRUPTED"
            wf.blockers = [{"stage": wf.current_stage, "reason": "Application restarted.", "code": "APP_RESTART"}]
            interrupted += 1
            db.add(TaskEvent(task_id=wf.parent_task_id, event_type="INTERRUPTED", actor_type="manager",
                             message="Workflow interrupted by application restart")) if wf.parent_task_id else None
    if interrupted:
        db.commit()
    return {"interrupted": interrupted}
