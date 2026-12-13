from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
from datetime import datetime

from app.database import get_db
from app.deps import get_workspace_id, require_boss
from app.models import (ContentPassport, ProductionAsset, C2PAManifest, C2PAVerificationRun, C2PASigner,
                        ProvenanceEvent, VerificationReport, AssetHashRecord)
from app.services import provenance as svc

router = APIRouter(tags=["provenance"])


class AssetRef(BaseModel):
    storage_reference: Optional[str] = None
    asset_id: Optional[str] = None
    title: Optional[str] = None


class SnapshotBody(BaseModel):
    project_id: Optional[str] = None
    asset_id: Optional[str] = None
    timeline_version: Optional[int] = None
    extra: Optional[dict] = None


class LineageBody(BaseModel):
    parent_asset_id: str
    child_asset_id: str
    relationship_type: str
    evidence_reference: Optional[str] = None


class ReportBody(BaseModel):
    asset_id: Optional[str] = None
    passport_id: Optional[str] = None
    report_type: str = "JSON"


def _resolve(db, asset_id, storage_reference):
    if storage_reference:
        return storage_reference
    try:
        pa = db.query(ProductionAsset).filter(ProductionAsset.id == asset_id).first()
    except Exception:
        pa = None
    if pa and pa.storage_reference:
        return pa.storage_reference
    raise HTTPException(400, "storage_reference required for this asset")


@router.get("/passports/{pid}")
def get_passport(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    p = db.query(ContentPassport).filter(ContentPassport.id == pid, ContentPassport.workspace_id == workspace_id).first()
    if not p:
        raise HTTPException(404, "passport not found")
    return {"passport_id": str(p.id), "asset_id": p.asset_id, "project_id": p.project_id,
            "manifest": p.manifest, "checksum": p.checksum, "status": p.status,
            "version": p.passport_version, "created_at": p.created_at.isoformat()}


@router.get("/passports/{pid}/versions")
def get_versions(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    p = db.query(ContentPassport).filter(ContentPassport.id == pid, ContentPassport.workspace_id == workspace_id).first()
    if not p:
        raise HTTPException(404, "passport not found")
    return svc.list_versions(db, pid)


@router.post("/passports/{pid}/snapshot")
def snapshot(pid: str, body: SnapshotBody, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    p = db.query(ContentPassport).filter(ContentPassport.id == pid, ContentPassport.workspace_id == workspace_id).first()
    if not p:
        raise HTTPException(404, "passport not found")
    pv = svc.create_snapshot(db, pid, body.project_id, body.asset_id, body.timeline_version, body.extra)
    return {"id": str(pv.id), "version": pv.version_number, "checksum": pv.snapshot_checksum}


@router.get("/passports/{pid}/lineage")
def passport_lineage(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    p = db.query(ContentPassport).filter(ContentPassport.id == pid, ContentPassport.workspace_id == workspace_id).first()
    if not p:
        raise HTTPException(404, "passport not found")
    return svc.lineage_graph(db, workspace_id, p.asset_id)


@router.get("/passports/{pid}/export")
def export_passport(pid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    p = db.query(ContentPassport).filter(ContentPassport.id == pid, ContentPassport.workspace_id == workspace_id).first()
    if not p:
        raise HTTPException(404, "passport not found")
    return svc.export_passport(db, pid)


@router.post("/integrity/assets/{asset_id}/hash")
def hash_asset(asset_id: str, body: AssetRef, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    ref = _resolve(db, asset_id, body.storage_reference)
    path = svc._root() / ref
    rec = svc.record_hash(db, asset_id, path)
    return {"asset_id": asset_id, "status": rec.calculation_status, "digest": rec.digest,
            "file_size": rec.file_size, "algorithm": rec.algorithm}


@router.post("/integrity/assets/{asset_id}/verify")
def verify_hash(asset_id: str, body: AssetRef, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    ref = _resolve(db, asset_id, body.storage_reference)
    path = svc._root() / ref
    if not path.exists():
        return {"asset_id": asset_id, "status": "HASH_FAILED", "error": "asset not found"}
    digest, size = svc.sha256_file(path)
    last = db.query(AssetHashRecord).filter(AssetHashRecord.asset_id == asset_id).order_by(AssetHashRecord.calculated_at.desc()).first()
    if not last or not last.digest:
        return {"asset_id": asset_id, "status": "NOT_CHECKED", "digest": digest}
    if last.digest == digest:
        return {"asset_id": asset_id, "status": "HASH_VERIFIED", "digest": digest}
    svc.log_event(db, None, asset_id, "ASSET_HASH_MISMATCH",
                  {"stored": last.digest, "actual": digest})
    return {"asset_id": asset_id, "status": "HASH_MISMATCH", "stored": last.digest, "actual": digest}


@router.get("/integrity/assets/{asset_id}/history")
def hash_history(asset_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    items = db.query(AssetHashRecord).filter(AssetHashRecord.asset_id == asset_id).order_by(AssetHashRecord.calculated_at.desc()).all()
    return [{"id": str(i.id), "digest": i.digest, "algorithm": i.algorithm, "status": i.calculation_status,
             "calculated_at": i.calculated_at.isoformat()} for i in items]


@router.get("/c2pa/capabilities")
def c2pa_capabilities():
    return svc.capabilities()


@router.post("/c2pa/assets/{asset_id}/inspect")
def inspect_asset(asset_id: str, body: AssetRef, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    ref = _resolve(db, asset_id, body.storage_reference)
    return svc.verify_asset(db, ref, asset_id)


@router.post("/c2pa/assets/{asset_id}/sign")
def sign_asset(asset_id: str, body: AssetRef, db: Session = Depends(get_db),
               workspace_id: str = Depends(get_workspace_id), _=Depends(require_boss)):
    ref = _resolve(db, asset_id, body.storage_reference)
    return svc.sign_asset(db, ref, asset_id=asset_id, title=body.title, workspace_id=workspace_id)


@router.post("/c2pa/assets/{asset_id}/verify")
def verify_asset(asset_id: str, body: AssetRef, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    ref = _resolve(db, asset_id, body.storage_reference)
    return svc.verify_asset(db, ref, asset_id)


@router.get("/c2pa/assets/{asset_id}/manifest")
def get_manifest(asset_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    m = db.query(C2PAManifest).filter(C2PAManifest.asset_id == asset_id).order_by(C2PAManifest.created_at.desc()).first()
    if not m:
        raise HTTPException(404, "manifest not found")
    return {"id": str(m.id), "storage_reference": m.manifest_storage_reference,
            "sdk_version": m.sdk_version, "signing_status": m.signing_status,
            "embedding_status": m.embedding_status}


@router.get("/c2pa/assets/{asset_id}/verification")
def get_verification(asset_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    r = db.query(C2PAVerificationRun).filter(C2PAVerificationRun.asset_id == asset_id).order_by(C2PAVerificationRun.created_at.desc()).first()
    if not r:
        raise HTTPException(404, "verification not found")
    return {"id": str(r.id), "manifest_status": r.manifest_status, "signature_status": r.signature_status,
            "binding_status": r.binding_status, "trust_status": r.trust_status,
            "revocation_status": r.revocation_status, "ingredient_status": r.ingredient_status,
            "overall_status": r.overall_status, "report": r.report, "created_at": r.created_at.isoformat()}


@router.get("/signers")
def signers(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    svc.ensure_test_signer(db, workspace_id)
    return svc.list_signers(db, workspace_id)


@router.get("/signers/{sid}")
def signer(sid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    s = db.query(C2PASigner).filter(C2PASigner.id == sid).first()
    if not s:
        raise HTTPException(404, "signer not found")
    return {"id": str(s.id), "name": s.signer_name, "environment": s.environment, "status": s.status,
            "fingerprint": s.certificate_fingerprint, "subject": s.certificate_subject,
            "issuer": s.certificate_issuer, "expires_at": s.expires_at.isoformat() if s.expires_at else None}


@router.post("/signers/{sid}/test")
def test_signer(sid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), _=Depends(require_boss)):
    s = db.query(C2PASigner).filter(C2PASigner.id == sid).first()
    if not s:
        raise HTTPException(404, "signer not found")
    return {"status": "OK" if s.status == "ACTIVE" else "DISABLED", "signer_id": str(s.id)}


@router.post("/signers/{sid}/disable")
def disable_signer(sid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), _=Depends(require_boss)):
    s = db.query(C2PASigner).filter(C2PASigner.id == sid).first()
    if not s:
        raise HTTPException(404, "signer not found")
    s.status = "DISABLED"; db.commit()
    svc.log_event(db, None, None, "SIGNER_DISABLED", {"signer_id": sid})
    return {"status": "DISABLED"}


@router.get("/signers/{sid}/certificate-status")
def cert_status(sid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    s = db.query(C2PASigner).filter(C2PASigner.id == sid).first()
    if not s:
        raise HTTPException(404, "signer not found")
    return {"status": s.status, "fingerprint": s.certificate_fingerprint,
            "expires_at": s.expires_at.isoformat() if s.expires_at else None}


@router.get("/provenance/assets/{asset_id}/events")
def events(asset_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    items = db.query(ProvenanceEvent).filter(ProvenanceEvent.asset_id == asset_id).order_by(ProvenanceEvent.created_at.desc()).all()
    return [{"id": str(i.id), "event_type": i.event_type, "actor": i.actor_id,
             "previous_event_hash": i.previous_event_hash, "event_hash": i.event_hash,
             "created_at": i.created_at.isoformat()} for i in items]


@router.get("/provenance/assets/{asset_id}/verify-chain")
def verify_chain(asset_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return svc.verify_chain(db)


@router.post("/verification/reports")
def create_report(body: ReportBody, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    payload = {"asset_id": body.asset_id, "passport_id": body.passport_id,
               "created_at": datetime.utcnow().isoformat(), "type": body.report_type}
    import json, hashlib
    chk = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    r = VerificationReport(id=svc.new_uuid(), asset_id=body.asset_id, passport_id=body.passport_id,
                           report_type=body.report_type, report_checksum=chk)
    db.add(r); db.commit(); db.refresh(r)
    return {"id": str(r.id), "report_type": r.report_type, "checksum": chk}


@router.get("/verification/reports/{rid}")
def get_report(rid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    r = db.query(VerificationReport).filter(VerificationReport.id == rid).first()
    if not r:
        raise HTTPException(404, "report not found")
    return {"id": str(r.id), "asset_id": r.asset_id, "passport_id": r.passport_id,
            "report_type": r.report_type, "checksum": r.report_checksum,
            "created_at": r.created_at.isoformat()}
