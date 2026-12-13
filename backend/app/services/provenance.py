import hashlib
import json
import os
import subprocess
from datetime import datetime
from pathlib import Path
from sqlalchemy.orm import Session

from app.models import (
    ContentPassport, PassportVersion, AssetHashRecord, AssetLineageNode, AssetLineageEdge,
    C2PAManifest, C2PASigner, C2PAVerificationRun, C2PAIngredient, SigningOperation,
    ProvenanceEvent, VerificationReport, ProductionAsset, ProductionRenderJob, DeliveryPackage,
)
from app.models.base import new_uuid
from app.services.media_storage import storage_root


def _root():
    return storage_root()


def _signing_dir():
    d = Path(__file__).resolve().parents[2] / "var" / "signing"
    d.mkdir(parents=True, exist_ok=True)
    return d


def ensure_test_signer(db: Session, workspace_id: str | None = None):
    existing = db.query(C2PASigner).filter(C2PASigner.environment == "DEVELOPMENT").first()
    d = _signing_dir()
    cert = d / "cert.pem"
    key = d / "key.pem"
    chain = d / "chain.pem"
    if not (cert.exists() and key.exists() and chain.exists()):
        ca_key = d / "ca.key"
        ca_pem = d / "ca.pem"
        csr = d / "leaf.csr"
        ext = d / "ext.cnf"
        ext.write_text("keyUsage=digitalSignature\nextendedKeyUsage=emailProtection\n")
        subprocess.run(["openssl", "genrsa", "-out", str(ca_key), "2048"], capture_output=True, check=True)
        subprocess.run(["openssl", "req", "-x509", "-new", "-nodes", "-key", str(ca_key), "-sha256", "-days", "30",
                        "-out", str(ca_pem), "-subj", "//CN=CreatorOS Test CA"], capture_output=True, check=True)
        subprocess.run(["openssl", "genrsa", "-out", str(key), "2048"], capture_output=True, check=True)
        subprocess.run(["openssl", "req", "-new", "-key", str(key), "-out", str(csr),
                        "-subj", "//CN=CreatorOS Test Signer"], capture_output=True, check=True)
        subprocess.run(["openssl", "x509", "-req", "-in", str(csr), "-CA", str(ca_pem), "-CAkey", str(ca_key),
                        "-CAcreateserial", "-out", str(cert), "-days", "30", "-sha256", "-extfile", str(ext)],
                       capture_output=True, check=True)
        chain.write_text(cert.read_text() + ca_pem.read_text())
    fp = subprocess.run(["openssl", "x509", "-in", str(cert), "-noout", "-fingerprint", "-sha256"],
                        capture_output=True, text=True).stdout.strip()
    subject = subprocess.run(["openssl", "x509", "-in", str(cert), "-noout", "-subject"],
                              capture_output=True, text=True).stdout.strip()
    issuer = subprocess.run(["openssl", "x509", "-in", str(cert), "-noout", "-issuer"],
                             capture_output=True, text=True).stdout.strip()
    if not existing:
        s = C2PASigner(id=new_uuid(), workspace_id=workspace_id, signer_name="CreatorOS Development Test Signer",
                       certificate_fingerprint=fp, certificate_subject=subject, certificate_issuer=issuer,
                       key_provider="LOCAL_TEST", environment="DEVELOPMENT", status="ACTIVE")
        db.add(s); db.commit(); db.refresh(s)
        return s
    existing.certificate_fingerprint = fp
    existing.certificate_subject = subject
    existing.certificate_issuer = issuer
    db.commit()
    return existing


def sha256_file(path: Path):
    h = hashlib.sha256()
    size = 0
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk); size += len(chunk)
    return h.hexdigest(), size


def record_hash(db, asset_id, path, version=1):
    if not path.exists():
        rec = AssetHashRecord(id=new_uuid(), asset_id=asset_id, asset_version=version, calculation_status="HASH_FAILED")
        db.add(rec); db.commit(); db.refresh(rec)
        return rec
    digest, size = sha256_file(path)
    rec = AssetHashRecord(id=new_uuid(), asset_id=asset_id, asset_version=version, algorithm="sha256",
                          digest=digest, file_size=size, calculation_status="HASH_VERIFIED")
    db.add(rec); db.commit(); db.refresh(rec)
    return rec


def _last_event_hash(db):
    last = db.query(ProvenanceEvent).order_by(ProvenanceEvent.created_at.desc()).first()
    return last.event_hash if last else None


def log_event(db, passport_id, asset_id, event_type, payload, actor="boss"):
    prev = _last_event_hash(db)
    body = json.dumps({"passport_id": passport_id, "asset_id": asset_id, "event_type": event_type,
                       "payload": payload, "previous": prev, "at": datetime.utcnow().isoformat()}, sort_keys=True)
    h = hashlib.sha256(body.encode()).hexdigest()
    ev = ProvenanceEvent(id=new_uuid(), passport_id=passport_id, asset_id=asset_id, event_type=event_type,
                         actor_id=actor, event_payload=payload, previous_event_hash=prev, event_hash=h)
    db.add(ev); db.commit(); db.refresh(ev)
    return ev


def verify_chain(db):
    items = db.query(ProvenanceEvent).order_by(ProvenanceEvent.created_at.asc()).all()
    prev = None
    for ev in items:
        if ev.previous_event_hash != prev:
            return {"valid": False, "at_event": str(ev.id)}
        prev = ev.event_hash
    return {"valid": True, "events": len(items)}


def create_snapshot(db, passport_id, project_id=None, asset_id=None, timeline_version=None, extra=None):
    p = db.query(ContentPassport).filter(ContentPassport.id == passport_id).first()
    if not p:
        return None
    snap = {"passport_id": str(p.id), "asset_id": p.asset_id, "project_id": p.project_id,
            "checksum": p.checksum, "manifest": p.manifest, "extra": extra or {},
            "created_at": datetime.utcnow().isoformat()}
    checksum = hashlib.sha256(json.dumps(snap, sort_keys=True).encode()).hexdigest()
    v = db.query(PassportVersion).filter(PassportVersion.passport_id == p.id).count() + 1
    pv = PassportVersion(id=new_uuid(), passport_id=p.id, version_number=v, project_id=project_id or p.project_id,
                         asset_id=asset_id or p.asset_id, timeline_version=timeline_version,
                         passport_snapshot=snap, snapshot_checksum=checksum)
    db.add(pv); db.commit(); db.refresh(pv)
    log_event(db, str(p.id), p.asset_id, "PASSPORT_SNAPSHOT", {"version": v, "checksum": checksum})
    return pv


def list_versions(db, passport_id):
    items = db.query(PassportVersion).filter(PassportVersion.passport_id == passport_id).order_by(PassportVersion.version_number.desc()).all()
    return [{"id": str(i.id), "version": i.version_number, "checksum": i.snapshot_checksum,
             "created_at": i.created_at.isoformat()} for i in items]


def add_lineage(db, workspace_id, parent_asset_id, child_asset_id, relationship, node_type_parent="SOURCE", node_type_child="DERIVED", evidence=None):
    parent = db.query(AssetLineageNode).filter(AssetLineageNode.asset_id == parent_asset_id, AssetLineageNode.workspace_id == workspace_id).first()
    if not parent:
        parent = AssetLineageNode(id=new_uuid(), asset_id=parent_asset_id, node_type=node_type_parent, workspace_id=workspace_id)
        db.add(parent); db.commit(); db.refresh(parent)
    child = db.query(AssetLineageNode).filter(AssetLineageNode.asset_id == child_asset_id, AssetLineageNode.workspace_id == workspace_id).first()
    if not child:
        child = AssetLineageNode(id=new_uuid(), asset_id=child_asset_id, node_type=node_type_child, workspace_id=workspace_id)
        db.add(child); db.commit(); db.refresh(child)
    edge = AssetLineageEdge(id=new_uuid(), parent_node_id=parent.id, child_node_id=child.id,
                            relationship_type=relationship, evidence_reference=evidence)
    db.add(edge); db.commit(); db.refresh(edge)
    return edge


def lineage_graph(db, workspace_id, asset_id):
    nodes = db.query(AssetLineageNode).filter(AssetLineageNode.workspace_id == workspace_id).all()
    ids = [n.id for n in nodes]
    edges = db.query(AssetLineageEdge).filter(AssetLineageEdge.parent_node_id.in_(ids)).all() if ids else []
    node_map = {str(n.id): {"id": str(n.id), "asset_id": n.asset_id, "type": n.node_type} for n in nodes}
    out_edges = [{"id": str(e.id), "from": node_map.get(str(e.parent_node_id), {}).get("asset_id"),
                  "to": node_map.get(str(e.child_node_id), {}).get("asset_id"),
                  "relationship": e.relationship_type} for e in edges]
    # collect connected set
    return {"asset_id": asset_id, "nodes": list(node_map.values()), "edges": out_edges}


def _c2pa_import():
    try:
        import c2pa
        return c2pa
    except Exception:
        return None


def capabilities():
    c2pa = _c2pa_import()
    if not c2pa:
        return {"available": False, "sdk": None, "supported_formats": []}
    try:
        formats = c2pa.Builder.get_supported_mime_types()
    except Exception:
        formats = []
    return {"available": True, "sdk": "c2pa-python", "version": getattr(c2pa, "version", None),
            "sdk_version": getattr(c2pa, "sdk_version", None), "supported_formats": formats}


def _analyze_validation(r):
    try:
        res = r.get_validation_results()
    except Exception:
        res = {}
    active = (res or {}).get("activeManifest", {}) if isinstance(res, dict) else {}
    failures = active.get("failure", []) or []
    successes = active.get("success", []) or []
    codes = [f.get("code", "") for f in failures]
    sig_ok = any("claimSignature" in c for c in [s.get("code", "") for s in successes]) and not any("claimSignature" in c for c in codes)
    binding_mismatch = any(("hash" in c.lower()) or ("mismatch" in c.lower()) for c in codes)
    untrusted = any("untrusted" in c for c in codes)
    hard_failures = [c for c in codes if "untrusted" not in c]
    overall = "INVALID" if hard_failures else ("VALID_BUT_UNTRUSTED" if untrusted else "VALID_WITH_WARNINGS")
    return {"valid": not hard_failures, "codes": codes,
            "signature_status": "VALID" if sig_ok else ("INVALID" if any("signature" in c.lower() for c in codes) else "NOT_CHECKED"),
            "binding_status": "MISMATCH" if binding_mismatch else "VALID",
            "trust_status": "UNTRUSTED" if untrusted else ("UNKNOWN" if failures else "NOT_EVALUATED"),
            "overall": overall,
            "results": res}


def sign_asset(db, storage_reference, asset_id=None, title=None, workspace_id=None):
    c2pa = _c2pa_import()
    if not c2pa:
        return {"status": "NOT_CONFIGURED", "error": "c2pa SDK unavailable"}
    signer = ensure_test_signer(db, workspace_id)
    d = _signing_dir()
    cert = (d / "chain.pem").read_text()
    key = (d / "key.pem").read_text()
    src = _root() / storage_reference
    if not src.exists():
        return {"status": "FAILED", "error": "asset not found"}
    op = SigningOperation(id=new_uuid(), asset_id=asset_id or storage_reference, signer_id=signer.id, status="RUNNING")
    db.add(op); db.commit(); db.refresh(op)
    try:
        info = c2pa.C2paSignerInfo(c2pa.C2paSigningAlg.PS256, cert.encode(), key.encode(), None)
        c2pa_signer = c2pa.Signer.from_info(info)
        manifest = {
            "claim_generator": "CreatorOS/1.0",
            "title": title or src.name,
            "assertions": [{
                "label": "c2pa.actions",
                "data": {"actions": [{"action": "c2pa.created",
                                       "digitalSourceType": "http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia"}]}
            }]
        }
        out = src.parent / (src.stem + "_signed" + src.suffix)
        b = c2pa.Builder(json.dumps(manifest))
        b.sign_file(str(src), str(out), c2pa_signer)
        if not out.exists():
            raise RuntimeError("signed output missing")
        # verify
        r = c2pa.Reader(str(out))
        analysis = _analyze_validation(r)
        valid = analysis["valid"]
        report = json.loads(r.json())
        final_digest, _ = sha256_file(out)
        rel = str(out.relative_to(_root())).replace("\\", "/")
        new_manifest = C2PAManifest(id=new_uuid(), asset_id=asset_id, passport_id=None,
                                    c2pa_spec_version="2.x", sdk_version=str(getattr(c2pa, "sdk_version", "unknown")),
                                    manifest_storage_reference=rel, signing_status="SIGNED", embedding_status="EMBEDDED")
        db.add(new_manifest); db.commit(); db.refresh(new_manifest)
        run = C2PAVerificationRun(id=new_uuid(), asset_id=asset_id, manifest_id=new_manifest.id,
                                  sdk_version=str(getattr(c2pa, "sdk_version", "unknown")),
                                  manifest_status="WELL_FORMED", signature_status=analysis["signature_status"],
                                  binding_status=analysis["binding_status"], trust_status=analysis["trust_status"],
                                  revocation_status="NOT_CHECKED", ingredient_status="NOT_CHECKED",
                                  overall_status=analysis["overall"],
                                  report=report)
        db.add(run); db.commit(); db.refresh(run)
        op.status = "COMPLETED"; op.completed_at = datetime.utcnow(); op.operation_reference = rel
        db.commit()
        log_event(db, None, asset_id or storage_reference, "C2PA_SIGNED", {"output": rel, "valid": valid})
        return {"status": "SIGNED", "output": rel, "valid": valid, "codes": analysis["codes"],
                "fingerprint": signer.certificate_fingerprint,
                "verification_id": str(run.id), "manifest_id": str(new_manifest.id),
                "final_checksum": final_digest, "trust": "UNTRUSTED"}
    except Exception as e:
        op.status = "FAILED"; op.error_details = str(e); op.completed_at = datetime.utcnow(); db.commit()
        log_event(db, None, asset_id or storage_reference, "C2PA_SIGN_FAILED", {"error": str(e)})
        return {"status": "FAILED", "error": str(e)}


def verify_asset(db, storage_reference, asset_id=None):
    c2pa = _c2pa_import()
    if not c2pa:
        return {"status": "NOT_CONFIGURED"}
    path = _root() / storage_reference
    if not path.exists():
        return {"status": "FAILED", "error": "asset not found"}
    try:
        r = c2pa.Reader(str(path))
        analysis = _analyze_validation(r)
        report = json.loads(r.json())
        digest, _ = sha256_file(path)
        return {"status": analysis["overall"], "manifest_present": True,
                "signature_status": analysis["signature_status"],
                "binding_status": analysis["binding_status"],
                "trust_status": analysis["trust_status"], "revocation_status": "NOT_CHECKED",
                "overall": analysis["overall"], "codes": analysis["codes"],
                "sha256": digest, "report": report}
    except Exception as e:
        return {"status": "NO_MANIFEST", "error": str(e)}


def list_signers(db, workspace_id):
    items = db.query(C2PASigner).filter((C2PASigner.workspace_id == workspace_id) | (C2PASigner.workspace_id.is_(None))).all()
    return [{"id": str(i.id), "name": i.signer_name, "environment": i.environment, "status": i.status,
             "fingerprint": i.certificate_fingerprint, "subject": i.certificate_subject} for i in items]


def export_passport(db, passport_id):
    p = db.query(ContentPassport).filter(ContentPassport.id == passport_id).first()
    if not p:
        return None
    return {"passport_id": str(p.id), "asset_id": p.asset_id, "project_id": p.project_id,
            "manifest": p.manifest, "checksum": p.checksum, "status": p.status,
            "schema": "creatoros.passport.v1"}
