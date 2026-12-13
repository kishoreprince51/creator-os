from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Any, Dict, Optional

from app.database import get_db
from app.deps import get_current_user, get_workspace_id, require_boss
from app.models import SystemSetting

router = APIRouter(prefix="/settings", tags=["settings"])


class SettingUpsert(BaseModel):
    key: str
    value: Dict[str, Any] = {}
    description: Optional[str] = None



@router.get("")
def list_settings(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    items = db.query(SystemSetting).filter(SystemSetting.workspace_id == workspace_id).all()
    return [{"id": str(s.id), "key": s.key, "value": s.value or {}, "description": s.description} for s in items]


@router.post("")
def upsert_setting(payload: SettingUpsert, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    s = db.query(SystemSetting).filter(SystemSetting.workspace_id == workspace_id, SystemSetting.key == payload.key).first()
    if s:
        s.value = payload.value
        s.description = payload.description or s.description
    else:
        s = SystemSetting(workspace_id=workspace_id, key=payload.key, value=payload.value, description=payload.description)
        db.add(s)
    db.commit()
    db.refresh(s)
    return {"id": str(s.id), "key": s.key}
