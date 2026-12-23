from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_workspace_id, require_boss
from app.services.media_quality import quality_report

router = APIRouter(prefix="/media/quality", tags=["media-quality"])


@router.get("/report")
def report(path: str = Query(...), db: Session = Depends(get_db),
           workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    try:
        return quality_report(path)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
