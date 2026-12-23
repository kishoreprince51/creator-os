from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_workspace_id, require_boss
from app.services.media_discovery import search_media

router = APIRouter(prefix="/media/discovery", tags=["media-discovery"])


@router.get("/providers")
def providers():
    return [
        {"name": "openverse", "media_types": ["image", "audio"], "license_metadata": True},
        {"name": "wikimedia_commons", "media_types": ["image"], "license_metadata": True},
    ]


@router.get("/search")
def search(
    provider: str = Query(...),
    media_type: str = Query("image"),
    query: str = Query(..., min_length=1),
    page_size: int = Query(10, ge=1, le=20),
    commercial: bool = Query(True),
    modification: bool = Query(True),
    db: Session = Depends(get_db),
    workspace_id: str = Depends(get_workspace_id),
    current_user=Depends(require_boss),
):
    try:
        return search_media(provider, media_type, query, page_size=page_size,
                           commercial=commercial, modification=modification)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
