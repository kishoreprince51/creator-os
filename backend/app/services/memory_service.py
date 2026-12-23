"""Persistent, provenance-aware memory for autonomous production.

Memory is workspace-scoped. Secrets are refused. Duplicates are removed by
checksum. Entries can be expired, verified and soft-deleted.
"""
from __future__ import annotations

import hashlib
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.automation import MemoryRecord
from app.models.base import new_uuid

SECRET_HINTS = ("secret", "token", "password", "api_key", "apikey", "credential", "private_key", "client_secret")


class SecretInMemoryError(ValueError):
    pass


class MemoryService:
    def _looks_secret(self, *parts: str) -> bool:
        text = " ".join(p.lower() for p in parts if p)
        return any(h in text for h in SECRET_HINTS)

    def store(self, db: Session, workspace_id: str, memory_type: str, key: str,
              content: Optional[str] = None, content_json: Optional[Dict[str, Any]] = None,
              provenance: Optional[str] = None, source_id: Optional[str] = None,
              confidence: Optional[float] = None, ttl_days: Optional[int] = None) -> Dict[str, Any]:
        if self._looks_secret(key, content or ""):
            raise SecretInMemoryError("Refusing to store secrets in agent memory")
        if content_json and self._looks_secret(str(content_json)):
            raise SecretInMemoryError("Refusing to store secrets in agent memory")
        checksum = hashlib.sha256(f"{memory_type}|{key}|{content or ''}".encode("utf-8")).hexdigest()
        existing = db.query(MemoryRecord).filter(
            MemoryRecord.workspace_id == workspace_id,
            MemoryRecord.checksum == checksum,
            MemoryRecord.deleted.is_(False),
        ).first()
        if existing:
            existing.last_verified_at = datetime.utcnow()
            existing.updated_at = datetime.utcnow()
            if content_json is not None:
                existing.content_json = content_json
            db.commit()
            return {"id": str(existing.id), "deduplicated": True, "status": "UPDATED"}
        expires = None
        if ttl_days:
            from datetime import timedelta
            expires = datetime.utcnow() + timedelta(days=int(ttl_days))
        rec = MemoryRecord(
            id=new_uuid(), workspace_id=workspace_id, memory_type=memory_type, key=key[:200],
            content=content, content_json=content_json or {}, provenance=provenance,
            source_id=str(source_id) if source_id else None, confidence=confidence,
            checksum=checksum, active=True, deleted=False, expires_at=expires,
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
        return {"id": str(rec.id), "deduplicated": False, "status": "CREATED"}

    def list(self, db: Session, workspace_id: str, memory_type: Optional[str] = None,
             include_deleted: bool = False, limit: int = 200) -> List[Dict[str, Any]]:
        q = db.query(MemoryRecord).filter(MemoryRecord.workspace_id == workspace_id)
        if memory_type:
            q = q.filter(MemoryRecord.memory_type == memory_type)
        if not include_deleted:
            q = q.filter(MemoryRecord.deleted.is_(False))
        now = datetime.utcnow()
        out = []
        for r in q.order_by(MemoryRecord.created_at.desc()).limit(limit).all():
            expired = bool(r.expires_at and r.expires_at < now)
            out.append({**self.to_dict(r), "expired": expired})
        return out

    def get(self, db: Session, workspace_id: str, record_id: str) -> Optional[Dict[str, Any]]:
        r = db.query(MemoryRecord).filter(MemoryRecord.id == record_id,
                                          MemoryRecord.workspace_id == workspace_id).first()
        return self.to_dict(r) if r else None

    def verify(self, db: Session, workspace_id: str, record_id: str) -> Optional[Dict[str, Any]]:
        r = db.query(MemoryRecord).filter(MemoryRecord.id == record_id,
                                          MemoryRecord.workspace_id == workspace_id).first()
        if not r:
            return None
        r.last_verified_at = datetime.utcnow()
        db.commit()
        return self.to_dict(r)

    def delete(self, db: Session, workspace_id: str, record_id: str) -> Optional[Dict[str, Any]]:
        r = db.query(MemoryRecord).filter(MemoryRecord.id == record_id,
                                          MemoryRecord.workspace_id == workspace_id).first()
        if not r:
            return None
        r.deleted = True
        r.active = False
        r.deleted_at = datetime.utcnow()
        db.commit()
        return {"id": str(r.id), "deleted": True}

    def purge_expired(self, db: Session, workspace_id: str) -> int:
        now = datetime.utcnow()
        rows = db.query(MemoryRecord).filter(
            MemoryRecord.workspace_id == workspace_id,
            MemoryRecord.deleted.is_(False),
            MemoryRecord.expires_at.is_not(None),
            MemoryRecord.expires_at < now,
        ).all()
        for r in rows:
            r.deleted = True
            r.active = False
            r.deleted_at = now
        if rows:
            db.commit()
        return len(rows)

    def to_dict(self, r: MemoryRecord) -> Dict[str, Any]:
        return {
            "id": str(r.id), "memory_type": r.memory_type, "key": r.key, "content": r.content,
            "content_json": r.content_json or {}, "provenance": r.provenance, "source_id": r.source_id,
            "confidence": r.confidence, "checksum": r.checksum, "active": r.active,
            "deleted": r.deleted, "deleted_at": r.deleted_at.isoformat() if r.deleted_at else None,
            "expires_at": r.expires_at.isoformat() if r.expires_at else None,
            "last_verified_at": r.last_verified_at.isoformat() if r.last_verified_at else None,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }


memory_service = MemoryService()
