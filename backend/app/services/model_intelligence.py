from datetime import datetime
from sqlalchemy.orm import Session
from app.models import AIModel, AIModelLicense, AIProvider, ProviderModelSupport, ProviderTermsHistory, ModelBenchmark, BenchmarkDataset, ModelRoutingProfile, ModelRoutingDecision, AIGenerationJob, ProviderUsageRecord, ProviderHealthRecord, HardwareProfile, ModelResourceCompatibility, ModelDiscoveryRecord
from app.models.base import new_uuid


def create_model(db: Session, data):
    m = AIModel(id=new_uuid(), model_name=data["model_name"], model_family=data.get("model_family"),
                developer=data.get("developer"), repository_url=data.get("repository_url"),
                model_card_url=data.get("model_card_url"), documentation_url=data.get("documentation_url"),
                model_version=data.get("model_version"), capabilities=data.get("capabilities"),
                architecture=data.get("architecture"), technical_metadata=data.get("technical_metadata"),
                availability_status=data.get("availability_status", "UNKNOWN"), last_verified_at=datetime.utcnow())
    db.add(m); db.commit(); db.refresh(m)
    return m


def list_models(db: Session):
    items = db.query(AIModel).all()
    return [{"id": str(i.id), "model_name": i.model_name, "developer": i.developer, "capabilities": i.capabilities,
             "availability_status": i.availability_status, "model_version": i.model_version} for i in items]


def get_model(db, mid):
    m = db.query(AIModel).filter(AIModel.id == mid).first()
    if not m:
        return None
    lic = db.query(AIModelLicense).filter(AIModelLicense.model_id == m.id).first()
    return {"id": str(m.id), "model_name": m.model_name, "developer": m.developer, "capabilities": m.capabilities,
            "technical_metadata": m.technical_metadata, "license": {"license_name": lic.license_name, "commercial_use_status": lic.commercial_use_status} if lic else None}


def add_model_license(db, model_id, data):
    lic = AIModelLicense(id=new_uuid(), model_id=model_id, license_name=data.get("license_name"),
                         license_version=data.get("license_version"), license_url=data.get("license_url"),
                         commercial_use_status=data.get("commercial_use_status", "UNKNOWN"),
                         modification_status=data.get("modification_status", "UNKNOWN"),
                         attribution_requirements=data.get("attribution_requirements"),
                         restrictions=data.get("restrictions"), evidence_reference=data.get("evidence_reference"),
                         review_status=data.get("review_status", "PENDING"))
    db.add(lic); db.commit(); db.refresh(lic)
    return {"id": str(lic.id)}


def create_provider(db, data):
    p = AIProvider(id=new_uuid(), provider_name=data["provider_name"], provider_type=data["provider_type"],
                   official_url=data.get("official_url"), documentation_url=data.get("documentation_url"),
                   region=data.get("region"), authentication_type=data.get("authentication_type"),
                   base_endpoint=data.get("base_endpoint"), status=data.get("status", "NOT_CONFIGURED"),
                   enabled_by_boss=data.get("enabled_by_boss", "false"))
    db.add(p); db.commit(); db.refresh(p)
    return p


def list_providers(db):
    items = db.query(AIProvider).all()
    return [{"id": str(i.id), "provider_name": i.provider_name, "provider_type": i.provider_type, "status": i.status,
             "enabled_by_boss": i.enabled_by_boss} for i in items]


def health_check(db, pid):
    p = db.query(AIProvider).filter(AIProvider.id == pid).first()
    if not p:
        return None
    # no real network; status remains
    rec = ProviderHealthRecord(id=new_uuid(), provider_id=p.id, status=p.status, latency=None, error_rate=None, test_type="manual")
    db.add(rec); db.commit()
    p.last_health_check = datetime.utcnow()
    db.commit()
    return {"provider_id": str(p.id), "status": p.status, "note": "No live test performed"}


def test_connection(db, pid):
    p = db.query(AIProvider).filter(AIProvider.id == pid).first()
    if not p:
        return None
    # not configured unless endpoint present
    if not p.base_endpoint:
        p.status = "NOT_CONFIGURED"
    db.commit()
    return {"provider_id": str(p.id), "status": p.status, "live_test": False}


def add_provider_terms(db, pid, data):
    t = ProviderTermsHistory(id=new_uuid(), provider_id=pid, terms_version=data.get("terms_version"),
                             terms_url=data.get("terms_url"), data_retention=data.get("data_retention"),
                             training_policy=data.get("training_policy"), commercial_conditions=data.get("commercial_conditions"),
                             restrictions=data.get("restrictions"), verified_at=datetime.utcnow())
    db.add(t); db.commit(); db.refresh(t)
    return {"id": str(t.id)}


def create_benchmark_dataset(db, data):
    ds = BenchmarkDataset(id=new_uuid(), dataset_name=data["dataset_name"], source_url=data.get("source_url"),
                          license=data.get("license"), version=data.get("version"),
                          supported_tasks=data.get("supported_tasks"), checksum=data.get("checksum"),
                          approval_status=data.get("approval_status", "PENDING"))
    db.add(ds); db.commit(); db.refresh(ds)
    return ds


def list_datasets(db):
    items = db.query(BenchmarkDataset).all()
    return [{"id": str(i.id), "dataset_name": i.dataset_name, "license": i.license, "approval_status": i.approval_status} for i in items]


def create_benchmark(db, data):
    b = ModelBenchmark(id=new_uuid(), model_id=data["model_id"], provider_id=data.get("provider_id"),
                       benchmark_type=data["benchmark_type"], dataset_id=data.get("dataset_id"),
                       configuration=data.get("configuration"), model_version=data.get("model_version"),
                       environment=data.get("environment"), benchmark_status="PENDING")
    db.add(b); db.commit(); db.refresh(b)
    return b


def list_benchmarks(db):
    items = db.query(ModelBenchmark).all()
    return [{"id": str(i.id), "model_id": str(i.model_id), "benchmark_type": i.benchmark_type, "status": i.benchmark_status,
             "executed_at": i.executed_at.isoformat() if i.executed_at else None} for i in items]


def record_benchmark_result(db, bid, metrics, status="COMPLETED"):
    b = db.query(ModelBenchmark).filter(ModelBenchmark.id == bid).first()
    if not b:
        return None
    b.result_metrics = metrics
    b.benchmark_status = status
    b.executed_at = datetime.utcnow()
    db.commit()
    return {"id": str(b.id), "status": b.benchmark_status}


def compare_benchmarks(db, model_ids):
    items = db.query(ModelBenchmark).filter(ModelBenchmark.model_id.in_(model_ids)).all()
    return [{"id": str(i.id), "model_id": str(i.model_id), "type": i.benchmark_type, "status": i.benchmark_status,
             "metrics": i.result_metrics} for i in items]


def detect_hardware(db, workspace_id):
    # placeholder detection; real values unknown
    hp = HardwareProfile(id=new_uuid(), workspace_id=workspace_id, cpu="UNKNOWN", ram_total=None, ram_available=None,
                         gpu="UNKNOWN", vram_total=None, vram_available=None, operating_system="Windows",
                         runtime_metadata={"note": "Manual verification required"}, detected_at=datetime.utcnow())
    db.add(hp); db.commit(); db.refresh(hp)
    return hp


def list_hardware(db, workspace_id):
    items = db.query(HardwareProfile).filter(HardwareProfile.workspace_id == workspace_id).all()
    return [{"id": str(i.id), "cpu": i.cpu, "ram_total": i.ram_total, "gpu": i.gpu, "vram_total": i.vram_total,
             "detected_at": i.detected_at.isoformat()} for i in items]


def create_routing_profile(db, workspace_id, data):
    rp = ModelRoutingProfile(id=new_uuid(), workspace_id=workspace_id, profile_name=data["profile_name"],
                            priority_settings=data.get("priority_settings"), budget_rules=data.get("budget_rules"),
                            privacy_rules=data.get("privacy_rules"), fallback_rules=data.get("fallback_rules"),
                            enabled=data.get("enabled", "true"))
    db.add(rp); db.commit(); db.refresh(rp)
    return rp


def list_routing_profiles(db, workspace_id):
    items = db.query(ModelRoutingProfile).filter(ModelRoutingProfile.workspace_id == workspace_id).all()
    return [{"id": str(i.id), "profile_name": i.profile_name, "enabled": i.enabled} for i in items]


def resolve_routing(db, workspace_id, data):
    # simple: select first model with required capability and verified commercial license; no real benchmark
    capability = data.get("required_capability")
    candidates = db.query(AIModel).all()
    rejected = []
    eligible = []
    for m in candidates:
        caps = m.capabilities or []
        if capability and capability not in caps:
            rejected.append({"model_id": str(m.id), "reason": "capability_missing"})
            continue
        lics = db.query(AIModelLicense).filter(AIModelLicense.model_id == m.id).all()
        if not lics or not any(l.commercial_use_status == "COMMERCIAL_USE_ALLOWED_VERIFIED" for l in lics):
            rejected.append({"model_id": str(m.id), "reason": "license_not_verified"})
            continue
        eligible.append(m)
    selected = eligible[0] if eligible else None
    # provider: first enabled provider
    provider = None
    if selected:
        supports = db.query(ProviderModelSupport).filter(ProviderModelSupport.model_id == selected.id).all()
        if supports:
            provider = db.query(AIProvider).filter(AIProvider.id == supports[0].provider_id).first()
    decision = ModelRoutingDecision(id=new_uuid(), workspace_id=workspace_id, task_id=data.get("task_id"),
                                   selected_model_id=selected.id if selected else None,
                                   selected_provider_id=provider.id if provider else None,
                                   rejected_candidates=rejected,
                                   decision_reason="Selected first eligible model with verified license" if selected else "No eligible model",
                                   estimated_cost=data.get("estimated_cost"))
    db.add(decision); db.commit(); db.refresh(decision)
    return {"decision_id": str(decision.id), "selected_model_id": str(selected.id) if selected else None,
            "selected_provider_id": str(provider.id) if provider else None, "rejected": rejected,
            "reason": decision.decision_reason}


def create_job(db, workspace_id, data):
    job = AIGenerationJob(id=new_uuid(), workspace_id=workspace_id, task_id=data.get("task_id"),
                          model_id=data.get("model_id"), provider_id=data.get("provider_id"),
                          idempotency_key=data.get("idempotency_key"), request_metadata=data.get("request_metadata"),
                          estimated_cost=data.get("estimated_cost"), status="CREATED")
    db.add(job); db.commit(); db.refresh(job)
    return job


def get_job(db, jid, workspace_id):
    j = db.query(AIGenerationJob).filter(AIGenerationJob.id == jid, AIGenerationJob.workspace_id == workspace_id).first()
    if not j:
        return None
    return {"id": str(j.id), "status": j.status, "model_id": str(j.model_id) if j.model_id else None,
            "provider_id": str(j.provider_id) if j.provider_id else None, "estimated_cost": j.estimated_cost,
            "actual_cost": j.actual_cost}


def cancel_job(db, jid, workspace_id):
    j = db.query(AIGenerationJob).filter(AIGenerationJob.id == jid, AIGenerationJob.workspace_id == workspace_id).first()
    if not j:
        return False
    j.status = "CANCELLED"
    db.commit()
    return True


def record_usage(db, data):
    ru = ProviderUsageRecord(id=new_uuid(), provider_id=data["provider_id"], model_id=data.get("model_id"),
                            job_id=data.get("job_id"), input_units=data.get("input_units"),
                            output_units=data.get("output_units"), generated_duration=data.get("generated_duration"),
                            currency=data.get("currency", "USD"), estimated_cost=data.get("estimated_cost"),
                            actual_cost=data.get("actual_cost"))
    db.add(ru); db.commit(); db.refresh(ru)
    return {"id": str(ru.id)}


def list_usage(db):
    items = db.query(ProviderUsageRecord).all()
    return [{"id": str(i.id), "provider_id": str(i.provider_id), "model_id": str(i.model_id) if i.model_id else None,
             "actual_cost": i.actual_cost, "recorded_at": i.recorded_at.isoformat()} for i in items]


def cost_estimate(data):
    # simple: if unit_cost provided
    units = data.get("units", 0)
    unit_cost = data.get("unit_cost", 0)
    return {"estimated_cost": units * unit_cost, "currency": data.get("currency", "USD"), "note": "Estimate only"}


def dashboard(db, workspace_id):
    models = db.query(AIModel).all()
    providers = db.query(AIProvider).all()
    benchmarks = db.query(ModelBenchmark).all()
    jobs = db.query(AIGenerationJob).filter(AIGenerationJob.workspace_id == workspace_id).all()
    return {
        "models_total": len(models),
        "providers_total": len(providers),
        "benchmarks_total": len(benchmarks),
        "jobs_total": len(jobs),
    }
