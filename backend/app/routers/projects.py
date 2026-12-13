from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional

from app.database import get_db
from app.deps import get_current_user, get_workspace_id, require_boss
from app.models import Project
from app.schemas.project import ProjectCreate, ProjectUpdate, ProjectOut
from app.services.audit import record_audit
from app.services.notifications import create_notification

router = APIRouter(prefix="/projects", tags=["projects"])


def _to_out(p):
    return ProjectOut(
        id=str(p.id),
        workspace_id=str(p.workspace_id),
        name=p.name,
        description=p.description,
        topic=p.topic,
        language=p.language,
        target_audience=p.target_audience,
        platform_targets=p.platform_targets or [],
        requested_duration_seconds=p.requested_duration_seconds,
        budget_limit_cents=p.budget_limit_cents,
        status=p.status,
        created_at=p.created_at.isoformat() if p.created_at else "",
        updated_at=p.updated_at.isoformat() if p.updated_at else "",
    )


@router.get("")
def list_projects(q: Optional[str] = None, status: Optional[str] = None, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    query = db.query(Project).filter(Project.workspace_id == workspace_id)
    if q:
        query = query.filter(Project.name.ilike(f"%{q}%"))
    if status:
        query = query.filter(Project.status == status)
    total = query.count()
    items = query.order_by(Project.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {"items": [_to_out(p).model_dump() for p in items], "total": total, "page": page, "page_size": page_size}


@router.post("")
def create_project(payload: ProjectCreate, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    p = Project(
        workspace_id=workspace_id,
        owner_id=current_user.id,
        name=payload.name,
        description=payload.description,
        topic=payload.topic,
        language=payload.language,
        target_audience=payload.target_audience,
        platform_targets=payload.platform_targets,
        requested_duration_seconds=payload.requested_duration_seconds,
        budget_limit_cents=payload.budget_limit_cents,
        status="DRAFT",
    )
    db.add(p)
    db.commit()
    db.refresh(p)
    record_audit(db, workspace_id, "boss", "PROJECT_CREATED", actor_id=current_user.id, resource_type="project", resource_id=p.id)
    create_notification(db, workspace_id, "Project created", f"Project '{p.name}' created.", category="project", reference_type="project", reference_id=p.id)
    return _to_out(p).model_dump()


@router.get("/{project_id}")
def get_project(project_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    p = db.query(Project).filter(Project.id == project_id, Project.workspace_id == workspace_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
    return _to_out(p).model_dump()


@router.patch("/{project_id}")
def update_project(project_id: str, payload: ProjectUpdate, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    p = db.query(Project).filter(Project.id == project_id, Project.workspace_id == workspace_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(p, field, val)
    db.commit()
    db.refresh(p)
    record_audit(db, workspace_id, "boss", "PROJECT_UPDATED", actor_id=current_user.id, resource_type="project", resource_id=p.id)
    return _to_out(p).model_dump()


@router.delete("/{project_id}")
def delete_project(project_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    p = db.query(Project).filter(Project.id == project_id, Project.workspace_id == workspace_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
    db.delete(p)
    db.commit()
    record_audit(db, workspace_id, "boss", "PROJECT_DELETED", actor_id=current_user.id, resource_type="project", resource_id=project_id)
    return {"message": "deleted"}
