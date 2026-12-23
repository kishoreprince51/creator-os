from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.database import get_db
from app.deps import get_current_user, get_workspace_id, require_boss
from app.models import IntegrationConnection
from app.services.integration_registry import list_providers, health_all

router = APIRouter(prefix="/integrations", tags=["integrations"])


class IntegrationCreate(BaseModel):
    provider: str
    name: str
    config: dict = {}


@router.get("")
def list_integrations(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    items = db.query(IntegrationConnection).filter(IntegrationConnection.workspace_id == workspace_id).all()
    return [{"id": str(i.id), "workspace_id": str(i.workspace_id), "provider": i.provider, "name": i.name, "status": i.status, "enabled": i.enabled, "config": i.config or {}, "created_at": i.created_at.isoformat() if i.created_at else None} for i in items]


@router.post("")
def create_integration(payload: IntegrationCreate, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    i = IntegrationConnection(workspace_id=workspace_id, provider=payload.provider, name=payload.name, config=payload.config, status="DISCONNECTED", enabled=False)
    db.add(i)
    db.commit()
    db.refresh(i)
    return {"id": str(i.id), "provider": i.provider, "name": i.name, "status": i.status, "enabled": i.enabled}


@router.post("/{integration_id}/enable")
def enable_integration(integration_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    i = db.query(IntegrationConnection).filter(IntegrationConnection.id == integration_id, IntegrationConnection.workspace_id == workspace_id).first()
    if not i:
        raise HTTPException(status_code=404, detail="Integration not found")
    i.enabled = True
    i.status = "CONNECTED"
    db.commit()
    return {"id": str(i.id), "enabled": i.enabled, "status": i.status}


@router.get("/registry")
def registry():
    return {"providers": list_providers(), "health": health_all()}


@router.post("/{integration_id}/disable")
def disable_integration(integration_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    i = db.query(IntegrationConnection).filter(IntegrationConnection.id == integration_id, IntegrationConnection.workspace_id == workspace_id).first()
    if not i:
        raise HTTPException(status_code=404, detail="Integration not found")
    i.enabled = False
    i.status = "DISCONNECTED"
    db.commit()
    return {"id": str(i.id), "enabled": i.enabled, "status": i.status}
