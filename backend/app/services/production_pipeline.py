"""Unified video-production pipeline service.

Runs real media through a deterministic, persisted workflow:

  probe -> scene detection -> (optional captions) -> FFmpeg render
        -> technical QA -> compliance gate -> Boss approval record

Every stage produces a structured artifact with a unique id, job id, source,
timestamp, status, storage reference, configuration and error field.
Publishing stays blocked until the Boss approval is APPROVED and a platform
adapter is officially configured.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models import Approval
from app.models.base import new_uuid
from app.models.pipeline import ProductionPipelineRun
from app.services import moderation
from app.services.ffmpeg_skill_adapter import ffmpeg_skill
from app.services.media_storage import storage_root
from app.services.render_verification_service import render_verification_service
from app.services.scene_detection_service import scene_detection_service
from app.services.speech_adapter import speech_adapter


def _now() -> str:
    return datetime.utcnow().isoformat()


class ProductionPipelineService:
    name = "production_pipeline"

    def _artifact(self, job_id: str, kind: str, status: str, storage_ref: Optional[str] = None,
                  config: Optional[Dict[str, Any]] = None, error: Optional[str] = None,
                  extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        item: Dict[str, Any] = {
            "id": str(new_uuid()),
            "job_id": job_id,
            "kind": kind,
            "source": kind,
            "status": status,
            "storage_ref": storage_ref,
            "config": config or {},
            "error": error,
            "created_at": _now(),
        }
        if extra:
            item.update(extra)
        return item

    def run(self, db: Session, workspace_id: str, input_path: str,
            options: Optional[Dict[str, Any]] = None, project_id: Optional[str] = None,
            actor_id: Optional[str] = None) -> Dict[str, Any]:
        options = options or {}
        run = ProductionPipelineRun(
            id=new_uuid(), workspace_id=workspace_id, project_id=project_id,
            job_id="", status="RUNNING", input_path=input_path, config=options,
            artifacts=[], qa_report={}, compliance={}, created_at=datetime.utcnow(),
        )
        db.add(run)
        db.commit()
        db.refresh(run)
        job_id = str(run.id)
        run.job_id = job_id
        db.commit()

        artifacts: List[Dict[str, Any]] = []

        def finish(status: str, error: Optional[str] = None, output_path: Optional[str] = None,
                   qa: Optional[Dict[str, Any]] = None, compliance: Optional[Dict[str, Any]] = None,
                   approval_id: Optional[str] = None) -> Dict[str, Any]:
            run.status = status
            run.error = error
            run.output_path = output_path
            run.artifacts = artifacts
            if qa is not None:
                run.qa_report = qa
            if compliance is not None:
                run.compliance = compliance
            run.approval_id = approval_id
            run.completed_at = datetime.utcnow()
            db.commit()
            db.refresh(run)
            return self.to_dict(run)

        try:
            # 1. Probe (must be real, fail if not valid media)
            probe = ffmpeg_skill.probe(input_path)
            pdata = probe.get("data") or {}
            artifacts.append(self._artifact(
                job_id, "probe", probe.get("status", "FAILED"), storage_ref=input_path,
                extra={"summary": {k: pdata.get(k) for k in
                                   ("duration", "width", "height", "video_codec", "audio_codec",
                                    "video_streams", "audio_streams")}},
                error=probe.get("error"),
            ))
            if probe.get("status") != "OK":
                return finish("FAILED", error=f"Probe failed: {probe.get('error')}")
            duration = float(pdata.get("duration") or 0)

            # 2. Scene detection
            scenes = scene_detection_service.detect(
                input_path,
                threshold=float(options.get("scene_threshold", 27.0)),
                generate_thumbnails=bool(options.get("generate_thumbnails", True)),
            )
            artifacts.append(self._artifact(
                job_id, "scene_detection", scenes.get("status", "FAILED"),
                config={"threshold": options.get("scene_threshold", 27.0)},
                extra={"engine": scenes.get("engine"),
                       "scene_count": scenes.get("scene_count", 0),
                       "scenes": scenes.get("scenes", [])[:100]},
                error=scenes.get("error"),
            ))

            # 3. Optional captions from script text (estimated timing unless ASR ran)
            working_input = input_path
            caption_text = options.get("caption_text") or options.get("script")
            if caption_text:
                srt_info = speech_adapter.srt_from_script(str(caption_text), duration or 1.0)
                if srt_info.get("status") == "OK":
                    srt_key = f"work/pipeline_{job_id[:8]}/captions.srt"
                    write = speech_adapter.write_srt(srt_info["srt"], srt_key)
                    if write.get("status") == "OK":
                        cap_out = f"work/pipeline_{job_id[:8]}/captioned.mp4"
                        cap_res = ffmpeg_skill.caption(input_path, cap_out, subtitle_path=write["path"])
                        artifacts.append(self._artifact(
                            job_id, "captions", cap_res.get("status", "FAILED"), storage_ref=cap_out,
                            config={"method": srt_info.get("method"), "segments": len(srt_info.get("segments", []))},
                            error=cap_res.get("error"),
                        ))
                        if cap_res.get("status") in ("PASS", "PASS_WITH_WARNINGS"):
                            working_input = cap_out
                    else:
                        artifacts.append(self._artifact(job_id, "captions", "FAILED", error=write.get("error")))
                else:
                    artifacts.append(self._artifact(job_id, "captions", "FAILED", error=srt_info.get("error")))

            # 4. FFmpeg render (deterministic local)
            preset = options.get("preset") or "default"
            output_path = options.get("output_path") or f"renders/pipeline_{job_id[:8]}.mp4"
            render = ffmpeg_skill.render(working_input, output_path, preset=preset,
                                         width=options.get("width"), height=options.get("height"))
            artifacts.append(self._artifact(
                job_id, "render", render.get("status", "FAILED"), storage_ref=render.get("output_path"),
                config={"preset": preset, "resolution": render.get("resolution")},
                error=render.get("error"),
            ))
            if render.get("status") not in ("PASS", "PASS_WITH_WARNINGS"):
                return finish("FAILED", error=f"Render failed: {render.get('error')}")

            output_rel = render.get("output_path")

            # 5. Technical QA (real ffprobe/ffmpeg checks)
            qa = render_verification_service.verify(output_rel)
            artifacts.append(self._artifact(
                job_id, "technical_qa", qa.get("status", "FAILED"), storage_ref=output_rel,
                config={"checks": qa.get("checks", {})}, error=qa.get("error"),
            ))

            # 6. Compliance gate (moderation engine on text + metadata)
            compliance: Dict[str, Any] = {"decision": "NOT_RUN"}
            title = str(options.get("title") or "")
            texts = [t for t in [title, str(options.get("script") or options.get("caption_text") or "")] if t.strip()]
            try:
                mrun, findings = moderation.analyze_text_only(
                    db, workspace_id, project_id, None, "SCRIPT", texts or [title or "video"],
                    actor=actor_id or "production-pipeline",
                )
                compliance = {"decision": mrun.decision, "severity": getattr(mrun, "severity", None),
                              "moderation_run_id": str(mrun.id), "findings": len(findings or [])}
                artifacts.append(self._artifact(
                    job_id, "compliance", "PASS" if mrun.decision not in ("BLOCK", "RESTRICTED_ESCALATION") else "BLOCKED",
                    config={"decision": mrun.decision}, extra=compliance,
                ))
            except Exception as exc:
                compliance = {"decision": "ERROR", "error": str(exc)[:300]}
                artifacts.append(self._artifact(job_id, "compliance", "FAILED", error=str(exc)[:300]))

            if compliance.get("decision") in ("BLOCK", "RESTRICTED_ESCALATION"):
                return finish("BLOCKED", error="Compliance gate blocked the content.",
                              output_path=output_rel, qa=qa, compliance=compliance)

            qa_ok = qa.get("status") in ("PASS", "PASS_WITH_WARNINGS")
            if not qa_ok:
                return finish("FAILED", error="Technical QA failed.", output_path=output_rel,
                              qa=qa, compliance=compliance)

            # 7. Boss approval record (never auto-approved)
            approval = Approval(
                id=new_uuid(), workspace_id=workspace_id, project_id=project_id,
                approval_type="VIDEO_PUBLISHING", status="PENDING",
                requested_by=actor_id or "production-pipeline",
                payload={
                    "pipeline_run_id": job_id,
                    "output_path": output_rel,
                    "qa_status": qa.get("status"),
                    "compliance": compliance,
                    "platforms": options.get("platforms") or [],
                },
            )
            db.add(approval)
            db.commit()
            db.refresh(approval)
            artifacts.append(self._artifact(
                job_id, "boss_approval", "PENDING", storage_ref=output_rel,
                extra={"approval_id": str(approval.id)},
            ))

            # Publish stage stays blocked until Boss approves and a platform is configured.
            artifacts.append(self._artifact(
                job_id, "publishing", "BLOCKED",
                config={"reason": "Requires APPROVED Boss approval and configured official platform API."},
                extra={"approval_id": str(approval.id)},
            ))
            return finish("AWAITING_APPROVAL", output_path=output_rel, qa=qa,
                          compliance=compliance, approval_id=str(approval.id))
        except Exception as exc:
            return finish("FAILED", error=str(exc)[:600])

    def to_dict(self, run: ProductionPipelineRun) -> Dict[str, Any]:
        return {
            "id": str(run.id),
            "job_id": run.job_id,
            "status": run.status,
            "input_path": run.input_path,
            "output_path": run.output_path,
            "config": run.config or {},
            "artifacts": run.artifacts or [],
            "qa_report": run.qa_report or {},
            "compliance": run.compliance or {},
            "approval_id": run.approval_id,
            "error": run.error,
            "created_at": run.created_at.isoformat() if run.created_at else None,
            "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        }

    def get(self, db: Session, workspace_id: str, run_id: str) -> Optional[Dict[str, Any]]:
        run = db.query(ProductionPipelineRun).filter(
            ProductionPipelineRun.id == run_id,
            ProductionPipelineRun.workspace_id == workspace_id,
        ).first()
        return self.to_dict(run) if run else None

    def list(self, db: Session, workspace_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        runs = db.query(ProductionPipelineRun).filter(
            ProductionPipelineRun.workspace_id == workspace_id,
        ).order_by(ProductionPipelineRun.created_at.desc()).limit(limit).all()
        return [self.to_dict(r) for r in runs]


production_pipeline_service = ProductionPipelineService()
