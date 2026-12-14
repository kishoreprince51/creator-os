from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import List, Dict, Any, Optional

from app.database import get_db
from app.deps import get_workspace_id, require_boss
from app.services.pdf_export import generate_report_pdf

router = APIRouter(prefix="/exports", tags=["exports"])


class PDFSection(BaseModel):
    heading: str = ""
    paragraphs: List[str] = []
    items: List[str] = []


class PDFRequest(BaseModel):
    title: str
    sections: List[PDFSection] = []
    filename: Optional[str] = None


@router.post("/pdf")
def create_pdf(payload: PDFRequest, workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    path = generate_report_pdf(payload.title, [s.model_dump() for s in payload.sections], payload.filename)
    return {"filename": path.name, "path": str(path), "size": path.stat().st_size}


@router.get("/storage/health")
def storage_health():
    from app.services.storage import get_storage_provider
    return get_storage_provider().health_check()


@router.get("/hardware")
def hardware_info():
    from app.services.hardware import detect_all
    return detect_all()


@router.get("/providers")
def providers_info():
    from app.services.provider_detection import detect_all_providers
    return detect_all_providers()
