import uuid
import json
import re
from datetime import datetime
from sqlalchemy.orm import Session

from app.models import (
    CreativeProject, Script, Storyboard, StoryboardScene,
    GenerationProvider, GenerationModel, GenerationJob, GeneratedAsset,
    AudioGenerationJob, CreativeApproval, CreativeProfile, VoiceProfile,
)
from app.models.creator import CreativeBrief
from app.models.base import new_uuid
from app.services.llm_service import generate_json, generate
from app.services.voiceover_service import generate as vo_generate, health_check as vo_health


def seed_creator_models(db: Session, workspace_id: str):
    # providers
    providers = [
        ("Ollama (Local)", "llm", "AVAILABLE" if _ollama_available() else "NOT_CONFIGURED"),
        ("Windows SAPI", "tts", "AVAILABLE"),
        ("Video Generation (none configured)", "video", "NOT_CONFIGURED"),
        ("Music Generation (none configured)", "music", "NOT_CONFIGURED"),
        ("Sound Effects (none configured)", "sfx", "NOT_CONFIGURED"),
    ]
    existing = {p.provider_name for p in db.query(GenerationProvider).all()}
    for name, ptype, status in providers:
        if name in existing:
            continue
        p = GenerationProvider(id=new_uuid(), provider_name=name, provider_type=ptype, status=status,
                               capabilities={}, documentation_url=None)
        db.add(p)
        db.commit()
        db.refresh(p)
        if ptype == "llm":
            db.add(GenerationModel(id=new_uuid(), provider_id=p.id, model_name="qwen3:4b", model_version="qwen3:4b",
                                   capabilities={"text": True}, availability_status=status, last_verified_at=datetime.utcnow()))
        if ptype == "tts":
            db.add(GenerationModel(id=new_uuid(), provider_id=p.id, model_name="windows_sapi", model_version="1.0",
                                   capabilities={"tts": True}, availability_status=status, last_verified_at=datetime.utcnow()))
        db.commit()
    # voice profile default
    vprov = db.query(GenerationProvider).filter(GenerationProvider.provider_name == "Windows SAPI").first()
    if vprov:
        exists_vp = db.query(VoiceProfile).filter(VoiceProfile.workspace_id == workspace_id).first()
        if not exists_vp:
            db.add(VoiceProfile(id=new_uuid(), workspace_id=workspace_id, provider_id=vprov.id,
                                voice_id="default", language="en", voice_type="system", authorization_status="AUTHORIZED"))
            db.commit()


def _ollama_available():
    try:
        import httpx
        r = httpx.get("http://localhost:11434/api/tags", timeout=5)
        return r.status_code == 200
    except Exception:
        return False


def create_project(db: Session, workspace_id: str, data: dict) -> CreativeProject:
    cp = CreativeProject(
        id=new_uuid(), workspace_id=workspace_id, project_id=data.get("project_id"),
        title=data.get("title", "Untitled"), topic=data.get("topic"), objective=data.get("objective"),
        audience=data.get("audience"), language=data.get("language", "en"), content_type=data.get("content_type"),
        tone=data.get("tone"), target_duration=data.get("target_duration"), aspect_ratio=data.get("aspect_ratio", "16:9"),
        budget_limit=data.get("budget_limit"), status="DRAFT",
    )
    db.add(cp); db.commit(); db.refresh(cp)
    return cp


def _as_dict(data, title: str = "") -> dict:
    """The local model can return a JSON array instead of an object. Keep the
    content usable and never crash on a non-object answer."""
    if isinstance(data, dict):
        return data
    if isinstance(data, list):
        parts = []
        for item in data:
            if isinstance(item, dict):
                parts.append(str(item.get("narration") or item.get("text") or item.get("content") or ""))
            elif isinstance(item, str):
                parts.append(item)
        return {"title": title, "sections": data, "narration": " ".join(p for p in parts if p).strip()}
    return {"title": title, "raw": data}


def generate_brief(db: Session, cp: CreativeProject, research_report_ids=None) -> CreativeBrief:
    prompt = f"""Create a structured creative brief as JSON for a video about: {cp.topic}.
Objective: {cp.objective}. Audience: {cp.audience}. Tone: {cp.tone}. Duration: {cp.target_duration} seconds. Aspect: {cp.aspect_ratio}.
Return JSON with keys: suggested_title, alternative_titles, opening_hook, core_message, main_narrative, closing, call_to_action, visual_direction, narration_direction, audio_direction, known_limitations."""
    try:
        data = _as_dict(generate_json(prompt, max_tokens=1500), cp.title)
    except Exception as e:
        data = {"error": str(e)}
    brief = CreativeBrief(id=new_uuid(), creative_project_id=cp.id, brief_version=1,
                          brief_content=data, research_report_ids=research_report_ids or [],
                          approval_status="PENDING")
    db.add(brief); db.commit(); db.refresh(brief)
    return brief


def approve_brief(db: Session, brief: CreativeBrief, user_id: str):
    brief.approval_status = "APPROVED"
    brief.approved_by = user_id
    brief.approved_at = datetime.utcnow()
    db.commit()
    return brief


def generate_script(db: Session, cp: CreativeProject, brief: CreativeBrief, style: str = "short") -> Script:
    bc = brief.brief_content or {}
    prompt = f"""Write a {style} video script as JSON for topic: {cp.topic}.
Brief: {json.dumps(bc)[:2000]}.
Return JSON with keys: title, hook, introduction, main_content (array of sections), supporting_examples (array), conclusion, call_to_action, narration (full narration text), visual_directions (array), evidence_notes."""
    try:
        data = _as_dict(generate_json(prompt, max_tokens=1100, retries=0), cp.title)
    except Exception:
        # The model can answer as plain text even when it cannot finish a large
        # JSON object. Ask for the narration alone and keep it as real output.
        try:
            narration = generate(
                f"Write the spoken narration for a {style} video about: {cp.topic}. "
                f"Language: {cp.language}. Target duration: {cp.target_duration} seconds. "
                "Return the narration text only, no headings, no markdown.",
                max_tokens=500,
            ).strip()
            data = {"title": cp.title, "narration": narration, "format": "plain_text"}
        except Exception as e:
            data = {"error": str(e)}
    ver = db.query(Script).filter(Script.creative_project_id == cp.id).count() + 1
    script = Script(id=new_uuid(), creative_project_id=cp.id, version=ver, title=data.get("title", cp.title),
                    content=data, language=cp.language, estimated_duration=cp.target_duration,
                    evidence_references=[], status="DRAFT")
    db.add(script); db.commit(); db.refresh(script)
    return script


def _parse_duration(value, default: float = 5.0) -> float:
    """Convert model output such as "3s", "1.5 min" or 5 into seconds."""
    if isinstance(value, bool):
        return default
    if isinstance(value, (int, float)):
        return float(value)
    if not value:
        return default
    text = str(value).strip().lower()
    nums = re.findall(r"\d+(?:\.\d+)?", text)
    if not nums:
        return default
    seconds = float(nums[0])
    if "min" in text:
        seconds *= 60
    return seconds


def generate_storyboard(db: Session, cp: CreativeProject, script: Script) -> Storyboard:
    sc = script.content or {}
    prompt = f"""Create a storyboard as JSON array of scenes for script: {json.dumps(sc)[:3000]}.
Target duration {cp.target_duration}s. Return JSON object with key "scenes": array of objects with keys: title, narration, visual_description, camera_direction, lighting, duration, generation_prompt, negative_prompt."""
    try:
        data = generate_json(prompt)
    except Exception as e:
        data = {"scenes": []}
    if isinstance(data, list):
        scenes = data
    elif isinstance(data, dict):
        scenes = data.get("scenes", [])
    else:
        scenes = []
    scenes = [s for s in scenes if isinstance(s, dict)]
    sb = Storyboard(id=new_uuid(), creative_project_id=cp.id, version=1, title=f"Storyboard for {cp.title}", status="DRAFT")
    db.add(sb); db.commit(); db.refresh(sb)
    for i, s in enumerate(scenes, 1):
        db.add(StoryboardScene(
            id=new_uuid(), storyboard_id=sb.id, scene_number=i,
            title=s.get("title"), narration=s.get("narration"),
            visual_description=s.get("visual_description"),
            camera_direction=s.get("camera_direction"), lighting=s.get("lighting"),
            duration=_parse_duration(s.get("duration")), generation_prompt=s.get("generation_prompt"),
            negative_prompt=s.get("negative_prompt"), status="DRAFT",
        ))
    db.commit()
    return sb


def create_generation_job(db: Session, cp: CreativeProject, scene_id: str, job_type: str, params: dict) -> GenerationJob:
    # video generation not configured; mark blocked
    provider = db.query(GenerationProvider).filter(GenerationProvider.provider_type == "video").first()
    model = db.query(GenerationModel).filter(GenerationModel.provider_id == provider.id).first() if provider else None
    job = GenerationJob(id=new_uuid(), creative_project_id=cp.id, scene_id=scene_id, provider_id=provider.id if provider else None,
                        model_id=model.id if model else None, job_type=job_type, input_parameters=params,
                        status="BLOCKED", error_details="No video generation provider configured.")
    db.add(job); db.commit(); db.refresh(job)
    return job


def create_voiceover_job(db: Session, storage, cp: CreativeProject, scene_id: str, text: str, output_dir: str) -> AudioGenerationJob:
    provider = db.query(GenerationProvider).filter(GenerationProvider.provider_name == "Windows SAPI").first()
    model = db.query(GenerationModel).filter(GenerationModel.provider_id == provider.id).first() if provider else None
    job = AudioGenerationJob(id=new_uuid(), creative_project_id=cp.id, scene_id=scene_id, audio_type="voiceover",
                             provider_id=provider.id if provider else None, model_id=model.id if model else None,
                             input_parameters={"text": text}, status="QUEUED")
    db.add(job); db.commit(); db.refresh(job)
    # execute synchronously
    try:
        out_path = f"{output_dir}/{job.id}.wav"
        vo_generate(text, out_path)
        # create generated asset
        from app.services.media_storage import LocalMediaStorage
        # store under media storage root relative? We'll just record path
        asset = GeneratedAsset(id=new_uuid(), creative_project_id=cp.id, scene_id=scene_id,
                               generation_job_id=None, asset_type="voiceover", storage_key=out_path,
                               duration=None, metadata_json={"provider": "windows_sapi"}, approval_status="PENDING")
        db.add(asset); db.commit(); db.refresh(asset)
        job.output_asset_id = asset.id
        job.status = "COMPLETED"
        job.completed_at = datetime.utcnow()
    except Exception as e:
        job.status = "FAILED"
        job.error_details = str(e)
        job.completed_at = datetime.utcnow()
    db.commit()
    return job


def production_package(db: Session, cp: CreativeProject) -> dict:
    brief = db.query(CreativeBrief).filter(CreativeBrief.creative_project_id == cp.id).order_by(CreativeBrief.created_at.desc()).first()
    scripts = db.query(Script).filter(Script.creative_project_id == cp.id).order_by(Script.version.desc()).all()
    storyboards = db.query(Storyboard).filter(Storyboard.creative_project_id == cp.id).order_by(Storyboard.version.desc()).all()
    jobs = db.query(GenerationJob).filter(GenerationJob.creative_project_id == cp.id).all()
    audio_jobs = db.query(AudioGenerationJob).filter(AudioGenerationJob.creative_project_id == cp.id).all()
    assets = db.query(GeneratedAsset).filter(GeneratedAsset.creative_project_id == cp.id).all()
    sb_list = []
    for sb in storyboards:
        scs = db.query(StoryboardScene).filter(StoryboardScene.storyboard_id == sb.id).order_by(StoryboardScene.scene_number).all()
        sb_list.append({"id": str(sb.id), "version": sb.version, "scenes": [{"id": str(sc.id), "number": sc.scene_number, "title": sc.title, "narration": sc.narration, "prompt": sc.generation_prompt, "duration": sc.duration} for sc in scs]})
    return {
        "creative_project": {"id": str(cp.id), "title": cp.title, "topic": cp.topic},
        "brief": {"id": str(brief.id), "content": brief.brief_content, "status": brief.approval_status} if brief else None,
        "scripts": [{"id": str(s.id), "version": s.version, "title": s.title, "content": s.content, "status": s.status} for s in scripts],
        "storyboards": sb_list,
        "generation_jobs": [{"id": str(j.id), "type": j.job_type, "status": j.status, "error": j.error_details} for j in jobs],
        "audio_jobs": [{"id": str(a.id), "type": a.audio_type, "status": a.status, "error": a.error_details} for a in audio_jobs],
        "generated_assets": [{"id": str(a.id), "type": a.asset_type, "storage_key": a.storage_key, "approval": a.approval_status} for a in assets],
    }
