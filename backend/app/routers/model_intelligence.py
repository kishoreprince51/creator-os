from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List, Any
from datetime import datetime

from app.database import get_db
from app.deps import get_workspace_id, require_boss
from app.models import *
from app.services.model_intelligence import *

router = APIRouter(prefix="/ai", tags=["model-intelligence"])


class ModelCreate(BaseModel):
    model_name: str
    model_family: Optional[str] = None
    developer: Optional[str] = None
    repository_url: Optional[str] = None
    model_card_url: Optional[str] = None
    documentation_url: Optional[str] = None
    model_version: Optional[str] = None
    capabilities: Optional[List[str]] = None
    architecture: Optional[str] = None
    technical_metadata: Optional[dict] = None
    availability_status: str = "UNKNOWN"


class LicenseCreate(BaseModel):
    license_name: Optional[str] = None
    license_version: Optional[str] = None
    license_url: Optional[str] = None
    commercial_use_status: str = "UNKNOWN"
    modification_status: str = "UNKNOWN"
    attribution_requirements: Optional[str] = None
    restrictions: Optional[dict] = None
    evidence_reference: Optional[str] = None
    review_status: str = "PENDING"


class ProviderCreate(BaseModel):
    provider_name: str
    provider_type: str
    official_url: Optional[str] = None
    documentation_url: Optional[str] = None
    region: Optional[str] = None
    authentication_type: Optional[str] = None
    base_endpoint: Optional[str] = None
    status: str = "NOT_CONFIGURED"
    enabled_by_boss: str = "false"


class TermsCreate(BaseModel):
    terms_version: Optional[str] = None
    terms_url: Optional[str] = None
    data_retention: Optional[str] = None
    training_policy: Optional[str] = None
    commercial_conditions: Optional[str] = None
    restrictions: Optional[dict] = None


class DatasetCreate(BaseModel):
    dataset_name: str
    source_url: Optional[str] = None
    license: Optional[str] = None
    version: Optional[str] = None
    supported_tasks: Optional[List[str]] = None
    checksum: Optional[str] = None
    approval_status: str = "PENDING"


class BenchmarkCreate(BaseModel):
    model_id: str
    provider_id: Optional[str] = None
    benchmark_type: str
    dataset_id: Optional[str] = None
    configuration: Optional[dict] = None
    model_version: Optional[str] = None
    environment: Optional[dict] = None


class RoutingProfileCreate(BaseModel):
    profile_name: str
    priority_settings: Optional[dict] = None
    budget_rules: Optional[dict] = None
    privacy_rules: Optional[dict] = None
    fallback_rules: Optional[dict] = None
    enabled: str = "true"


class RoutingResolve(BaseModel):
    task_id: Optional[str] = None
    required_capability: Optional[str] = None
    estimated_cost: Optional[float] = None


class JobCreate(BaseModel):
    task_id: Optional[str] = None
    model_id: Optional[str] = None
    provider_id: Optional[str] = None
    idempotency_key: Optional[str] = None
    request_metadata: Optional[dict] = None
    estimated_cost: Optional[float] = None


class UsageCreate(BaseModel):
    provider_id: str
    model_id: Optional[str] = None
    job_id: Optional[str] = None
    input_units: Optional[float] = None
    output_units: Optional[float] = None
    generated_duration: Optional[float] = None
    currency: str = "USD"
    estimated_cost: Optional[float] = None
    actual_cost: Optional[float] = None


class HardwareDetect(BaseModel):
    pass


class CostEstimate(BaseModel):
    units: float = 0
    unit_cost: float = 0
    currency: str = "USD"


# Models
@router.get("/models")
def list_models_ep(db: Session = Depends(get_db)):
    return list_models(db)


@router.post("/models")
def create_model_ep(body: ModelCreate, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    m = create_model(db, body.dict())
    return {"id": str(m.id)}


@router.get("/models/{mid}")
def get_model_ep(mid: str, db: Session = Depends(get_db)):
    r = get_model(db, mid)
    if not r:
        raise HTTPException(status_code=404, detail="not found")
    return r


@router.patch("/models/{mid}")
def patch_model_ep(mid: str, body: dict, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    m = db.query(AIModel).filter(AIModel.id == mid).first()
    if not m:
        raise HTTPException(status_code=404, detail="not found")
    for k, v in body.items():
        if hasattr(m, k):
            setattr(m, k, v)
    db.commit()
    return {"ok": True}


@router.get("/models/{mid}/capabilities")
def caps_ep(mid: str, db: Session = Depends(get_db)):
    m = db.query(AIModel).filter(AIModel.id == mid).first()
    if not m:
        raise HTTPException(status_code=404, detail="not found")
    return {"capabilities": m.capabilities}


@router.get("/models/{mid}/license")
def license_ep(mid: str, db: Session = Depends(get_db)):
    lic = db.query(AIModelLicense).filter(AIModelLicense.model_id == mid).first()
    if not lic:
        return {"license": None}
    return {"license_name": lic.license_name, "commercial_use_status": lic.commercial_use_status,
            "review_status": lic.review_status}


@router.post("/models/{mid}/licenses")
def add_license_ep(mid: str, body: LicenseCreate, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    return add_model_license(db, mid, body.dict())


# Providers
@router.get("/providers")
def list_providers_ep(db: Session = Depends(get_db)):
    return list_providers(db)


@router.post("/providers")
def create_provider_ep(body: ProviderCreate, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    p = create_provider(db, body.dict())
    return {"id": str(p.id)}


@router.get("/providers/{pid}")
def get_provider_ep(pid: str, db: Session = Depends(get_db)):
    p = db.query(AIProvider).filter(AIProvider.id == pid).first()
    if not p:
        raise HTTPException(status_code=404, detail="not found")
    return {"id": str(p.id), "provider_name": p.provider_name, "provider_type": p.provider_type, "status": p.status}


@router.post("/providers/{pid}/health")
def health_ep(pid: str, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    r = health_check(db, pid)
    if not r:
        raise HTTPException(status_code=404, detail="not found")
    return r


@router.post("/providers/{pid}/test-connection")
def test_conn_ep(pid: str, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    r = test_connection(db, pid)
    if not r:
        raise HTTPException(status_code=404, detail="not found")
    return r


@router.patch("/providers/{pid}/settings")
def patch_provider_ep(pid: str, body: dict, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    p = db.query(AIProvider).filter(AIProvider.id == pid).first()
    if not p:
        raise HTTPException(status_code=404, detail="not found")
    for k, v in body.items():
        if hasattr(p, k):
            setattr(p, k, v)
    db.commit()
    return {"ok": True}


@router.post("/providers/{pid}/terms")
def terms_ep(pid: str, body: TermsCreate, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    return add_provider_terms(db, pid, body.dict())


# Datasets
@router.get("/datasets")
def list_datasets_ep(db: Session = Depends(get_db)):
    return list_datasets(db)


@router.post("/datasets")
def create_dataset_ep(body: DatasetCreate, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    ds = create_benchmark_dataset(db, body.dict())
    return {"id": str(ds.id)}


# Benchmarks
@router.get("/benchmarks")
def list_benchmarks_ep(db: Session = Depends(get_db)):
    return list_benchmarks(db)


@router.post("/benchmarks")
def create_benchmark_ep(body: BenchmarkCreate, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    b = create_benchmark(db, body.dict())
    return {"id": str(b.id)}


@router.get("/benchmarks/{bid}")
def get_benchmark_ep(bid: str, db: Session = Depends(get_db)):
    b = db.query(ModelBenchmark).filter(ModelBenchmark.id == bid).first()
    if not b:
        raise HTTPException(status_code=404, detail="not found")
    return {"id": str(b.id), "model_id": str(b.model_id), "status": b.benchmark_status, "metrics": b.result_metrics}


@router.post("/benchmarks/{bid}/rerun")
def rerun_benchmark_ep(bid: str, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    b = db.query(ModelBenchmark).filter(ModelBenchmark.id == bid).first()
    if not b:
        raise HTTPException(status_code=404, detail="not found")
    b.benchmark_status = "PENDING"
    b.executed_at = None
    db.commit()
    return {"status": b.benchmark_status}


@router.post("/benchmarks/{bid}/result")
def record_result_ep(bid: str, body: dict, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    r = record_benchmark_result(db, bid, body.get("metrics", {}), body.get("status", "COMPLETED"))
    if not r:
        raise HTTPException(status_code=404, detail="not found")
    return r


@router.get("/benchmarks/compare")
def compare_ep(model_ids: str, db: Session = Depends(get_db)):
    ids = model_ids.split(",")
    return compare_benchmarks(db, ids)


# Routing
@router.get("/routing/profiles")
def list_profiles_ep(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return list_routing_profiles(db, workspace_id)


@router.post("/routing/profiles")
def create_profile_ep(body: RoutingProfileCreate, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    rp = create_routing_profile(db, workspace_id, body.dict())
    return {"id": str(rp.id)}


@router.patch("/routing/profiles/{pid}")
def patch_profile_ep(pid: str, body: dict, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    rp = db.query(ModelRoutingProfile).filter(ModelRoutingProfile.id == pid).first()
    if not rp:
        raise HTTPException(status_code=404, detail="not found")
    for k, v in body.items():
        if hasattr(rp, k):
            setattr(rp, k, v)
    db.commit()
    return {"ok": True}


@router.post("/routing/resolve")
def resolve_ep(body: RoutingResolve, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    return resolve_routing(db, workspace_id, body.dict())


@router.get("/routing/decisions")
def list_decisions(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    items = db.query(ModelRoutingDecision).filter(ModelRoutingDecision.workspace_id == workspace_id).all()
    return [{"id": str(i.id), "task_id": i.task_id, "selected_model_id": str(i.selected_model_id) if i.selected_model_id else None,
             "selected_provider_id": str(i.selected_provider_id) if i.selected_provider_id else None,
             "reason": i.decision_reason, "estimated_cost": i.estimated_cost} for i in items]


# Jobs
@router.post("/jobs")
def create_job_ep(body: JobCreate, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    j = create_job(db, workspace_id, body.dict())
    return {"id": str(j.id), "status": j.status}


@router.get("/jobs/{jid}")
def get_job_ep(jid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    r = get_job(db, jid, workspace_id)
    if not r:
        raise HTTPException(status_code=404, detail="not found")
    return r


@router.post("/jobs/{jid}/cancel")
def cancel_job_ep(jid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    ok = cancel_job(db, jid, workspace_id)
    if not ok:
        raise HTTPException(status_code=404, detail="not found")
    return {"ok": True}


# Usage
@router.get("/usage")
def list_usage_ep(db: Session = Depends(get_db)):
    return list_usage(db)


@router.post("/usage")
def record_usage_ep(body: UsageCreate, db: Session = Depends(get_db), current_user=Depends(require_boss)):
    return record_usage(db, body.dict())


# Hardware
@router.get("/hardware")
def list_hardware_ep(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return list_hardware(db, workspace_id)


@router.post("/hardware/detect")
def detect_hardware_ep(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    hp = detect_hardware(db, workspace_id)
    return {"id": str(hp.id)}


@router.get("/hardware/compatibility")
def compat_ep(db: Session = Depends(get_db)):
    items = db.query(ModelResourceCompatibility).all()
    return [{"id": str(i.id), "model_id": str(i.model_id), "status": i.compatibility_status} for i in items]


# Cost
@router.get("/cost-estimates")
def cost_ep(units: float = 0, unit_cost: float = 0, currency: str = "USD"):
    return cost_estimate({"units": units, "unit_cost": unit_cost, "currency": currency})


# Dashboard
@router.get("/dashboard")
def dashboard_ep(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return dashboard(db, workspace_id)
