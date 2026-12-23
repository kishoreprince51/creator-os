"""Media Artifact Service for Creator OS.

Manages media artifacts with provenance, licensing records, and
storage references. Tracks asset lineage and rights.
"""
from __future__ import annotations

import hashlib
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.base import new_uuid
from app.models import MediaAsset, MediaRights
from app.services.media_storage import storage_root, LocalMediaStorage


class MediaArtifactService:
    """Manages media artifacts with provenance and rights tracking."""

    def __init__(self):
        self.storage = LocalMediaStorage()

    def register_artifact(self, db: Session, workspace_id: str, project_id: Optional[str],
                          storage_key: str, artifact_type: str, source: str = "generated",
                          rights_status: str = "PENDING", metadata: Optional[Dict] = None) -> Dict[str, Any]:
        """Register a new media artifact."""
        path = self.storage.get(storage_key)
        if not path.exists():
            return {"status": "FAILED", "error": "Artifact file not found"}
        checksum = self._sha256(path)
        artifact_id = str(new_uuid())
        return {
            "artifact_id": artifact_id,
            "storage_key": storage_key,
            "artifact_type": artifact_type,
            "source": source,
            "checksum": checksum,
            "size_bytes": path.stat().st_size,
            "rights_status": rights_status,
            "metadata": metadata or {},
            "created_at": datetime.utcnow().isoformat(),
            "status": "REGISTERED",
        }

    def get_artifact(self, storage_key: str) -> Optional[Dict[str, Any]]:
        """Get artifact metadata."""
        path = self.storage.get(storage_key)
        if not path.exists():
            return None
        return {
            "storage_key": storage_key,
            "exists": True,
            "size_bytes": path.stat().st_size,
            "checksum": self._sha256(path),
            "path": str(path),
        }

    def verify_artifact(self, storage_key: str) -> Dict[str, Any]:
        """Verify an artifact exists and is valid."""
        path = self.storage.get(storage_key)
        if not path.exists():
            return {"status": "FAILED", "error": "Artifact not found"}
        if path.stat().st_size == 0:
            return {"status": "FAILED", "error": "Artifact is empty"}
        return {"status": "PASS", "storage_key": storage_key, "size_bytes": path.stat().st_size,
                "checksum": self._sha256(path)}

    def list_artifacts(self, db: Session, workspace_id: str, project_id: Optional[str] = None,
                       artifact_type: Optional[str] = None) -> List[Dict[str, Any]]:
        """List artifacts for a workspace/project."""
        q = db.query(MediaAsset).filter(MediaAsset.workspace_id == workspace_id)
        if project_id:
            q = q.filter(MediaAsset.project_id == project_id)
        items = q.all()
        return [{"id": str(i.id), "filename": i.original_filename, "type": i.media_type,
                 "status": i.status, "size": i.file_size, "checksum": i.checksum,
                 "storage_key": i.internal_storage_key} for i in items]

    def check_rights(self, db: Session, asset_id: str) -> Dict[str, Any]:
        """Check rights status for an artifact."""
        rights = db.query(MediaRights).filter(MediaRights.asset_id == asset_id).first()
        if not rights:
            return {"status": "UNKNOWN", "message": "No rights record found"}
        return {
            "status": rights.permission_status,
            "owner": rights.owner,
            "source_type": rights.source_type,
            "commercial": rights.commercial_permission,
            "modification": rights.modification_permission,
            "distribution": rights.distribution_permission,
        }

    def _sha256(self, path: Path) -> str:
        h = hashlib.sha256()
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                h.update(chunk)
        return h.hexdigest()


media_artifact_service = MediaArtifactService()
