from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List

from app.database import get_db
from app.deps import get_workspace_id, require_boss
from app.services import analytics as svc

router = APIRouter(prefix="/analytics", tags=["analytics"])


class ImportBody(BaseModel):
    publication_job_id: str
    metrics: List[dict]
    period_start: Optional[str] = None
    period_end: Optional[str] = None


class ExperimentCreate(BaseModel):
    name: str
    hypothesis: str
    platform: Optional[str] = None
    primary_metric: str = "views"
    evaluation_days: int = 7
    variants: List[dict]


class ObservationBody(BaseModel):
    variant_id: str
    metric: str
    value: float


class ForecastBody(BaseModel):
    metric: str = "views"
    publication_job_id: Optional[str] = None
    horizon_days: int = 7


class ReportBody(BaseModel):
    report_type: str = "WEEKLY"


class DecisionBody(BaseModel):
    approve: bool
    note: Optional[str] = None


@router.get("/sources")
def sources():
    return svc.SOURCES


@router.get("/sources/capabilities")
def source_capabilities():
    return svc.capabilities()


@router.post("/collect")
def collect(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id),
            current_user=Depends(require_boss)):
    return svc.collect(db, workspace_id, getattr(current_user, "email", "boss"))


@router.get("/collections")
def collections(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    from app.models import AnalyticsCollectionJob
    items = db.query(AnalyticsCollectionJob).filter(
        AnalyticsCollectionJob.workspace_id == workspace_id).order_by(
        AnalyticsCollectionJob.created_at.desc()).all()
    return [{"id": str(i.id), "platform": i.platform, "status": i.status, "source": i.source,
             "metrics_imported": i.metrics_imported, "error": i.error_details,
             "created_at": i.created_at.isoformat()} for i in items]


@router.get("/collections/{cid}")
def collection(cid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    from app.models import AnalyticsCollectionJob
    c = db.query(AnalyticsCollectionJob).filter(
        AnalyticsCollectionJob.id == cid, AnalyticsCollectionJob.workspace_id == workspace_id).first()
    if not c:
        raise HTTPException(404, "collection not found")
    return {"id": str(c.id), "platform": c.platform, "status": c.status,
            "metrics_imported": c.metrics_imported, "error": c.error_details}


@router.post("/collections/{cid}/retry")
def retry_collection(cid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id),
                     current_user=Depends(require_boss)):
    from app.models import AnalyticsCollectionJob
    c = db.query(AnalyticsCollectionJob).filter(
        AnalyticsCollectionJob.id == cid, AnalyticsCollectionJob.workspace_id == workspace_id).first()
    if not c:
        raise HTTPException(404, "collection not found")
    if c.source == "OFFICIAL_API":
        return {"status": "NOT_CONFIGURED", "message": "No analytics credentials or adapter are configured."}
    return {"status": c.status}


@router.post("/import")
def import_metrics(body: ImportBody, db: Session = Depends(get_db),
                   workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    c, err = svc.import_manual(db, workspace_id, body.publication_job_id, body.metrics,
                                getattr(current_user, "email", "boss"), body.period_start, body.period_end)
    if err:
        raise HTTPException(400, err)
    return {"collection_id": str(c.id), "metrics_imported": c.metrics_imported, "source": "MANUAL_IMPORT"}


@router.get("/overview")
def overview(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return svc.overview(db, workspace_id)


@router.get("/platforms")
def platforms(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return [svc.platform_view(db, workspace_id, p) for p in ("youtube", "instagram", "tiktok")]


@router.get("/platforms/{platform}")
def platform_view(platform: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return svc.platform_view(db, workspace_id, platform)


@router.get("/videos")
def videos(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return svc.videos(db, workspace_id)


@router.get("/videos/{publication_id}")
def video(publication_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    r = svc.video_detail(db, workspace_id, publication_id)
    if not r:
        raise HTTPException(404, "publication not found")
    return r


@router.get("/videos/{publication_id}/history")
def video_history(publication_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    r = svc.video_detail(db, workspace_id, publication_id)
    if not r:
        raise HTTPException(404, "publication not found")
    return r["history"]


@router.get("/comparisons")
def comparisons(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    data = svc.videos(db, workspace_id)
    return {"videos": data,
            "warning": "Views and reach use different platform definitions. Compare only after checking the measurement window."}


@router.get("/insights")
def insights(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return svc.insights(db, workspace_id)


@router.post("/insights/analyze")
def analyze_insights(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id),
                     current_user=Depends(require_boss)):
    return svc.recommend(db, workspace_id, getattr(current_user, "email", "analytics-agent"))


@router.get("/recommendations")
def recommendations(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return svc.list_recommendations(db, workspace_id)


@router.post("/recommendations/{rid}/approve")
def approve_recommendation(rid: str, body: DecisionBody, db: Session = Depends(get_db),
                            workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    r = svc.decide_recommendation(db, workspace_id, rid, getattr(current_user, "email", "boss"), True, body.note)
    if not r:
        raise HTTPException(404, "recommendation not found")
    return r


@router.post("/recommendations/{rid}/reject")
def reject_recommendation(rid: str, body: DecisionBody, db: Session = Depends(get_db),
                           workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    r = svc.decide_recommendation(db, workspace_id, rid, getattr(current_user, "email", "boss"), False, body.note)
    if not r:
        raise HTTPException(404, "recommendation not found")
    return r


@router.get("/learning")
def learning(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return svc.learning_records(db, workspace_id)


@router.get("/learning/approved")
def approved_learning(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return svc.learning_records(db, workspace_id, approved_only=True)


@router.post("/experiments")
def create_experiment(body: ExperimentCreate, db: Session = Depends(get_db),
                      workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    e, err = svc.create_experiment(db, workspace_id, getattr(current_user, "email", "boss"), body.name,
                                    body.hypothesis, body.platform, body.primary_metric, body.variants,
                                    body.evaluation_days)
    if err:
        raise HTTPException(400, err)
    return {"id": str(e.id), "status": e.status}


@router.get("/experiments")
def experiments(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    from app.models import ContentExperiment
    items = db.query(ContentExperiment).filter(ContentExperiment.workspace_id == workspace_id).all()
    return [{"id": str(e.id), "name": e.name, "hypothesis": e.hypothesis, "status": e.status,
             "platform": e.platform, "primary_metric": e.primary_metric, "result": e.result_summary} for e in items]


@router.get("/experiments/{eid}")
def experiment(eid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    from app.models import ContentExperiment
    e = db.query(ContentExperiment).filter(ContentExperiment.id == eid,
                                            ContentExperiment.workspace_id == workspace_id).first()
    if not e:
        raise HTTPException(404, "experiment not found")
    from app.models import ExperimentVariant
    vs = db.query(ExperimentVariant).filter(ExperimentVariant.experiment_id == e.id).all()
    return {"id": str(e.id), "name": e.name, "hypothesis": e.hypothesis, "status": e.status,
            "result": e.result_summary,
            "variants": [{"id": str(v.id), "name": v.name, "changes": v.changes} for v in vs]}


@router.post("/experiments/{eid}/start")
def start_experiment(eid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id),
                     current_user=Depends(require_boss)):
    e = svc.start_experiment(db, workspace_id, eid, getattr(current_user, "email", "boss"))
    if not e:
        raise HTTPException(404, "experiment not found")
    return {"status": e.status}


@router.post("/experiments/{eid}/observations")
def observation(eid: str, body: ObservationBody, db: Session = Depends(get_db),
                workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    e, err = svc.add_experiment_observation(db, workspace_id, eid, body.variant_id, body.metric, body.value)
    if err:
        raise HTTPException(400, err)
    return {"status": "RECORDED"}


@router.post("/experiments/{eid}/complete")
def complete_experiment(eid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id),
                        current_user=Depends(require_boss)):
    r = svc.complete_experiment(db, workspace_id, eid, getattr(current_user, "email", "boss"))
    if not r:
        raise HTTPException(404, "experiment not found")
    return r


@router.get("/experiments/{eid}/results")
def experiment_results(eid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    from app.models import ExperimentResult, ContentExperiment
    e = db.query(ContentExperiment).filter(ContentExperiment.id == eid,
                                            ContentExperiment.workspace_id == workspace_id).first()
    if not e:
        raise HTTPException(404, "experiment not found")
    items = db.query(ExperimentResult).filter(ExperimentResult.experiment_id == e.id).all()
    return [{"metric": i.metric, "control_mean": i.control_mean, "treatment_mean": i.treatment_mean,
             "difference": i.difference, "sample_size": i.sample_size, "confidence": i.confidence,
             "conclusion": i.conclusion} for i in items]


@router.post("/forecasts")
def create_forecast(body: ForecastBody, db: Session = Depends(get_db),
                    workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    return svc.forecast(db, workspace_id, body.metric, body.publication_job_id, body.horizon_days)


@router.get("/forecasts")
def forecasts(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return svc.list_forecasts(db, workspace_id)


@router.get("/reports")
def reports(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return svc.reports(db, workspace_id)


@router.post("/reports/generate")
def generate_report(body: ReportBody, db: Session = Depends(get_db),
                    workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    r = svc.generate_report(db, workspace_id, body.report_type, getattr(current_user, "email", "boss"))
    return {"id": str(r.id), "type": r.report_type}


@router.get("/reports/{rid}")
def report(rid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    from app.models import AnalyticsReport
    r = db.query(AnalyticsReport).filter(AnalyticsReport.id == rid,
                                          AnalyticsReport.workspace_id == workspace_id).first()
    if not r:
        raise HTTPException(404, "report not found")
    return {"id": str(r.id), "type": r.report_type, "content": r.content,
            "created_at": r.created_at.isoformat()}


@router.get("/alerts")
def alerts(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return svc.alerts(db, workspace_id)


@router.post("/alerts/detect")
def detect(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id),
           current_user=Depends(require_boss)):
    return svc.detect_anomalies(db, workspace_id)


@router.post("/alerts/{aid}/acknowledge")
def acknowledge(aid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id),
                current_user=Depends(require_boss)):
    a = svc.acknowledge_alert(db, workspace_id, aid, getattr(current_user, "email", "boss"))
    if not a:
        raise HTTPException(404, "alert not found")
    return {"status": a.status}


@router.get("/audit")
def audit(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return svc.audit_events(db, workspace_id)
