import math
import statistics
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from app.models import (
    PublishingJob, AnalyticsCollectionJob, AnalyticsMetricObservation,
    ContentPerformanceFeature, PerformanceBaseline, ContentExperiment,
    ExperimentVariant, ExperimentObservation, ExperimentResult,
    PerformanceRecommendation, AnalyticsLearningRecord, AnalyticsForecastRun,
    AnalyticsForecastPrediction, AnalyticsReport, AnalyticsAlert, AnalyticsAuditEvent,
)
from app.models.base import new_uuid

METRICS = {
    "views": {"unit": "count", "definition": "Platform-defined play or view count.", "comparability": "COMPARABLE_WITH_CAVEATS"},
    "impressions": {"unit": "count", "definition": "Times content was shown. Not equal to reach.", "comparability": "PLATFORM_SPECIFIC"},
    "reach": {"unit": "accounts", "definition": "Unique accounts that saw the content. Platform definition differs.", "comparability": "COMPARABLE_WITH_CAVEATS"},
    "likes": {"unit": "count", "definition": "Likes recorded by the platform.", "comparability": "DIRECTLY_COMPARABLE"},
    "comments": {"unit": "count", "definition": "Comments recorded by the platform.", "comparability": "DIRECTLY_COMPARABLE"},
    "shares": {"unit": "count", "definition": "Shares recorded by the platform.", "comparability": "COMPARABLE_WITH_CAVEATS"},
    "saves": {"unit": "count", "definition": "Saves recorded by the platform.", "comparability": "COMPARABLE_WITH_CAVEATS"},
    "watch_time_seconds": {"unit": "seconds", "definition": "Total watch time reported by the platform.", "comparability": "PLATFORM_SPECIFIC"},
    "avg_view_duration_seconds": {"unit": "seconds", "definition": "Average view duration reported by the platform.", "comparability": "COMPARABLE_WITH_CAVEATS"},
    "followers_gained": {"unit": "count", "definition": "Follower or subscriber gain attributed by the platform.", "comparability": "PLATFORM_SPECIFIC"},
    "ctr": {"unit": "ratio", "definition": "Click-through rate where the platform supplies it.", "comparability": "PLATFORM_SPECIFIC"},
}

SOURCES = [
    {"platform": "youtube", "api": "YouTube Analytics API v2", "docs": "https://developers.google.com/youtube/analytics/reference",
     "status": "NOT_CONFIGURED", "notes": "Data latency is commonly 48-72 hours. Scope yt-analytics.readonly."},
    {"platform": "instagram", "api": "Instagram Graph API insights", "docs": "https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-media/insights",
     "status": "NOT_CONFIGURED", "notes": "Professional account required. Data can be delayed up to 48 hours."},
    {"platform": "tiktok", "api": "TikTok Display API", "docs": "https://developers.tiktok.com/docs/en/display-api-overview",
     "status": "NOT_CONFIGURED", "notes": "Requires video.list. Some analytics need TikTok API for Business."},
    {"platform": "manual", "api": "CreatorOS manual import", "docs": None,
     "status": "AVAILABLE", "notes": "Authorized CSV or JSON values are stored with MANUAL_IMPORT provenance."},
]

MATRIX = {
    "youtube": {"views": "AVAILABLE", "watch_time_seconds": "AVAILABLE", "avg_view_duration_seconds": "AVAILABLE",
                "likes": "AVAILABLE", "comments": "AVAILABLE", "shares": "AVAILABLE",
                "followers_gained": "AVAILABLE", "impressions": "REQUIRES_PERMISSION", "ctr": "REQUIRES_PERMISSION",
                "reach": "NOT_SUPPORTED", "saves": "NOT_SUPPORTED"},
    "instagram": {"views": "AVAILABLE", "reach": "AVAILABLE", "likes": "AVAILABLE", "comments": "AVAILABLE",
                  "shares": "AVAILABLE", "saves": "AVAILABLE", "watch_time_seconds": "AVAILABLE_WITH_RESTRICTIONS",
                  "followers_gained": "AVAILABLE_WITH_RESTRICTIONS", "impressions": "NOT_SUPPORTED", "ctr": "NOT_SUPPORTED"},
    "tiktok": {"views": "AVAILABLE", "likes": "AVAILABLE", "comments": "AVAILABLE", "shares": "AVAILABLE",
               "reach": "AVAILABLE_WITH_RESTRICTIONS", "watch_time_seconds": "REQUIRES_APP_REVIEW",
               "avg_view_duration_seconds": "REQUIRES_APP_REVIEW", "saves": "REQUIRES_APP_REVIEW",
               "followers_gained": "NOT_SUPPORTED", "impressions": "NOT_SUPPORTED", "ctr": "NOT_SUPPORTED"},
}


def _audit(db, workspace_id, event, actor, detail):
    db.add(AnalyticsAuditEvent(id=new_uuid(), workspace_id=workspace_id, event_type=event,
                                actor_id=actor, detail=detail))
    db.commit()


def capabilities():
    return {"sources": SOURCES, "metrics": METRICS, "matrix": MATRIX,
            "note": "NOT_CONFIGURED means no credentials or adapter call is available. Unknown is not zero."}


def collect(db, workspace_id, actor="analytics-agent"):
    jobs = db.query(PublishingJob).filter(PublishingJob.workspace_id == workspace_id,
                                           PublishingJob.state == "PUBLISHED").all()
    created = []
    for j in jobs:
        existing = db.query(AnalyticsCollectionJob).filter(
            AnalyticsCollectionJob.workspace_id == workspace_id,
            AnalyticsCollectionJob.publication_job_id == j.id,
            AnalyticsCollectionJob.status == "NOT_CONFIGURED").first()
        if existing:
            continue
        c = AnalyticsCollectionJob(id=new_uuid(), workspace_id=workspace_id, publication_job_id=j.id,
                                    platform=j.platform, source="OFFICIAL_API", status="NOT_CONFIGURED",
                                    error_details="No authorized analytics credentials or tested adapter for this platform.",
                                    completed_at=datetime.utcnow())
        db.add(c); db.commit(); db.refresh(c)
        created.append(str(c.id))
    _audit(db, workspace_id, "ANALYTICS_COLLECTION_RUN", actor, {"jobs": len(created), "configured": False})
    return {"created": len(created), "collection_ids": created,
            "status": "NOT_CONFIGURED" if created else "NO_PUBLISHED_CONTENT"}


def _metric_meta(metric):
    if metric not in METRICS:
        return None
    return METRICS[metric]


def import_manual(db, workspace_id, publication_job_id, metrics, actor="boss", period_start=None, period_end=None):
    job = db.query(PublishingJob).filter(PublishingJob.id == publication_job_id,
                                          PublishingJob.workspace_id == workspace_id).first()
    if not job:
        return None, "publication job not found"
    if job.state != "PUBLISHED":
        return None, "only a published job can receive analytics"
    if not metrics:
        return None, "at least one metric is required"
    valid = []
    for m in metrics:
        name = m.get("metric")
        meta = _metric_meta(name)
        if not meta:
            return None, f"unknown metric: {name}"
        try:
            value = float(m.get("value"))
        except (TypeError, ValueError):
            return None, f"invalid value for {name}"
        if value < 0 and name not in ("followers_gained",):
            return None, f"negative value for {name}"
        valid.append((name, value, m.get("unit") or meta["unit"], m.get("source_metric"), m.get("period_start"), m.get("period_end")))
    c = AnalyticsCollectionJob(id=new_uuid(), workspace_id=workspace_id, publication_job_id=job.id,
                                platform=job.platform, source="MANUAL_IMPORT", status="COMPLETED",
                                started_at=datetime.utcnow(), completed_at=datetime.utcnow(),
                                metrics_imported=len(valid))
    db.add(c); db.commit(); db.refresh(c)
    for name, value, unit, source_metric, ps, pe in valid:
        meta = METRICS[name]
        db.add(AnalyticsMetricObservation(id=new_uuid(), workspace_id=workspace_id, collection_id=c.id,
                                           publication_job_id=job.id, platform=job.platform,
                                           platform_publication_id=job.publication_id, asset_id=job.asset_id,
                                           metric=name, source_metric=source_metric or name, value=value,
                                           unit=unit, period_start=_dt(ps), period_end=_dt(pe),
                                           collected_at=datetime.utcnow(), source="MANUAL_IMPORT",
                                           data_quality="VERIFIED", freshness="CURRENT",
                                           metric_definition=meta["definition"], comparability=meta["comparability"],
                                           raw_snapshot={"imported": True}))
    db.commit()
    _audit(db, workspace_id, "ANALYTICS_IMPORTED", actor, {"job_id": str(job.id), "metrics": len(valid)})
    return c, None


def _dt(v):
    if not v:
        return None
    if isinstance(v, datetime):
        return v
    try:
        return datetime.fromisoformat(str(v).replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        return None


def latest_observations(db, workspace_id):
    rows = db.query(AnalyticsMetricObservation).filter(
        AnalyticsMetricObservation.workspace_id == workspace_id).order_by(
        AnalyticsMetricObservation.collected_at.desc()).all()
    seen = {}
    for r in rows:
        key = (str(r.publication_job_id), r.metric)
        if key not in seen:
            seen[key] = r
    return list(seen.values())


def _job(db, workspace_id, job_id):
    return db.query(PublishingJob).filter(PublishingJob.id == job_id,
                                           PublishingJob.workspace_id == workspace_id).first()


def overview(db, workspace_id):
    obs = latest_observations(db, workspace_id)
    jobs = db.query(PublishingJob).filter(PublishingJob.workspace_id == workspace_id).all()
    published = [j for j in jobs if j.state == "PUBLISHED"]
    by_platform = {}
    for o in obs:
        p = by_platform.setdefault(o.platform, {})
        # Sums are only shown per metric and platform; no cross-platform total.
        p[o.metric] = p.get(o.metric, 0) + o.value
    collections = db.query(AnalyticsCollectionJob).filter(AnalyticsCollectionJob.workspace_id == workspace_id).all()
    failed = [c for c in collections if c.status not in ("COMPLETED", "NOT_CONFIGURED")]
    latest = max([o.collected_at for o in obs], default=None)
    return {"published_videos": len(published), "jobs": len(jobs),
            "metrics_available": len(obs), "platforms": by_platform,
            "collection_health": {"total": len(collections), "failed": len(failed),
                                   "not_configured": len([c for c in collections if c.status == "NOT_CONFIGURED"]),
                                   "last_success": latest.isoformat() if latest else None},
            "note": "Platform totals are separate. Metrics are not comparable without definition and window checks."}


def platform_view(db, workspace_id, platform):
    obs = [o for o in latest_observations(db, workspace_id) if o.platform == platform]
    return {"platform": platform, "metrics": {o.metric: {"value": o.value, "unit": o.unit,
                                                          "source": o.source, "quality": o.data_quality,
                                                          "availability": MATRIX.get(platform, {}).get(o.metric, "UNKNOWN")}
                                              for o in obs},
            "availability": MATRIX.get(platform, {}),
            "note": "A missing metric means it was not measured, not zero."}


def videos(db, workspace_id):
    jobs = db.query(PublishingJob).filter(PublishingJob.workspace_id == workspace_id).all()
    obs = latest_observations(db, workspace_id)
    by_job = {}
    for o in obs:
        by_job.setdefault(str(o.publication_job_id), {})[o.metric] = o.value
    return [{"publication_job_id": str(j.id), "platform": j.platform, "asset_id": j.asset_id,
             "publication_id": j.publication_id, "publication_url": j.publication_url,
             "state": j.state, "metrics": by_job.get(str(j.id), {}),
             "data_available": bool(by_job.get(str(j.id)))} for j in jobs]


def video_detail(db, workspace_id, publication_id):
    job = db.query(PublishingJob).filter(PublishingJob.workspace_id == workspace_id,
                                          PublishingJob.id == publication_id).first()
    if not job:
        job = db.query(PublishingJob).filter(PublishingJob.workspace_id == workspace_id,
                                              PublishingJob.publication_id == publication_id).first()
    if not job:
        return None
    obs = db.query(AnalyticsMetricObservation).filter(
        AnalyticsMetricObservation.publication_job_id == job.id).order_by(
        AnalyticsMetricObservation.collected_at.asc()).all()
    hist = {}
    for o in obs:
        hist.setdefault(o.metric, []).append({"value": o.value, "at": o.collected_at.isoformat(),
                                              "period_start": o.period_start.isoformat() if o.period_start else None,
                                              "source": o.source})
    return {"job_id": str(job.id), "platform": job.platform, "asset_id": job.asset_id,
            "publication_id": job.publication_id, "publication_url": job.publication_url,
            "history": hist, "note": "Only stored measurements are shown."}


def insights(db, workspace_id):
    jobs = db.query(PublishingJob).filter(PublishingJob.workspace_id == workspace_id,
                                           PublishingJob.state == "PUBLISHED").all()
    obs = latest_observations(db, workspace_id)
    views = [o for o in obs if o.metric == "views"]
    result = []
    by_platform = {}
    for o in views:
        by_platform.setdefault(o.platform, []).append(o)
    for platform, items in by_platform.items():
        n = len(items)
        if n < 3:
            result.append({"platform": platform, "metric": "views", "sample_size": n,
                           "confidence": "INSUFFICIENT_DATA",
                           "finding": "Not enough measured publications for a pattern."})
            continue
        mean = statistics.mean([i.value for i in items])
        for i in items:
            if mean > 0 and i.value >= mean * 1.5:
                result.append({"platform": platform, "metric": "views", "sample_size": n,
                               "confidence": "LOW" if n < 10 else "MEDIUM",
                               "finding": "One publication is above the platform mean. This is a correlation, not a cause.",
                               "publication_job_id": str(i.publication_job_id), "value": i.value, "baseline": mean})
    return {"insights": result, "measured_platforms": list(by_platform.keys()),
            "note": "Patterns use stored platform metrics only. Correlation is not causation."}


def recommend(db, workspace_id, actor="analytics-agent"):
    data = insights(db, workspace_id)
    created = []
    for i in data["insights"]:
        if i.get("confidence") in ("LOW", "MEDIUM"):
            r = PerformanceRecommendation(id=new_uuid(), workspace_id=workspace_id,
                                            recommendation="Study the top publication and test one similar opening or topic.",
                                            reason=i["finding"], metric=i.get("metric"), platform=i.get("platform"),
                                            evidence={"insights": data["insights"]}, sample_size=i.get("sample_size", 0),
                                            confidence=i["confidence"], status="PROPOSED",
                                            review_date=datetime.utcnow() + timedelta(days=30))
            db.add(r); db.commit(); db.refresh(r)
            created.append(str(r.id))
    _audit(db, workspace_id, "RECOMMENDATIONS_GENERATED", actor, {"count": len(created)})
    return {"created": created}


def list_recommendations(db, workspace_id):
    items = db.query(PerformanceRecommendation).filter(
        PerformanceRecommendation.workspace_id == workspace_id).order_by(
        PerformanceRecommendation.created_at.desc()).all()
    return [{"id": str(r.id), "recommendation": r.recommendation, "reason": r.reason,
             "metric": r.metric, "platform": r.platform, "sample_size": r.sample_size,
             "confidence": r.confidence, "status": r.status} for r in items]


def decide_recommendation(db, workspace_id, rid, actor, approve, note=None):
    r = db.query(PerformanceRecommendation).filter(
        PerformanceRecommendation.id == rid, PerformanceRecommendation.workspace_id == workspace_id).first()
    if not r:
        return None
    r.status = "APPROVED" if approve else "REJECTED"
    db.commit()
    lr = AnalyticsLearningRecord(id=new_uuid(), workspace_id=workspace_id, recommendation_id=r.id,
                                  lesson=r.recommendation, evidence=r.evidence,
                                  record_type="STATISTICAL_PATTERN",
                                  status="APPROVED" if approve else "REJECTED",
                                  approved_by=actor if approve else None,
                                  approved_at=datetime.utcnow() if approve else None,
                                  expires_at=datetime.utcnow() + timedelta(days=180) if approve else None)
    db.add(lr); db.commit(); db.refresh(lr)
    _audit(db, workspace_id, "RECOMMENDATION_DECISION", actor, {"recommendation_id": str(r.id), "approved": approve})
    return {"status": r.status, "learning_record_id": str(lr.id)}


def learning_records(db, workspace_id, approved_only=False):
    q = db.query(AnalyticsLearningRecord).filter(AnalyticsLearningRecord.workspace_id == workspace_id)
    if approved_only:
        q = q.filter(AnalyticsLearningRecord.status == "APPROVED")
    items = q.order_by(AnalyticsLearningRecord.created_at.desc()).all()
    return [{"id": str(i.id), "lesson": i.lesson, "type": i.record_type, "status": i.status,
             "approved_by": i.approved_by, "expires_at": i.expires_at.isoformat() if i.expires_at else None} for i in items]


def create_experiment(db, workspace_id, actor, name, hypothesis, platform, primary_metric,
                      variants, evaluation_days=7):
    if not variants or len(variants) < 2:
        return None, "at least two variants are required"
    if primary_metric not in METRICS:
        return None, "unknown primary metric"
    changed_keys = set()
    for v in variants:
        changed_keys.update((v.get("changes") or {}).keys())
    if len(changed_keys) > 1:
        return None, "change one variable at a time; multiple changes make the result ambiguous"
    e = ContentExperiment(id=new_uuid(), workspace_id=workspace_id, name=name, hypothesis=hypothesis,
                           platform=platform, primary_metric=primary_metric,
                           evaluation_days=evaluation_days, status="DRAFT", created_by=actor)
    db.add(e); db.commit(); db.refresh(e)
    for v in variants:
        db.add(ExperimentVariant(id=new_uuid(), experiment_id=e.id, name=v.get("name"),
                                  description=v.get("description"), changes=v.get("changes") or {}))
    db.commit()
    _audit(db, workspace_id, "EXPERIMENT_CREATED", actor, {"experiment_id": str(e.id)})
    return e, None


def start_experiment(db, workspace_id, eid, actor):
    e = db.query(ContentExperiment).filter(ContentExperiment.id == eid,
                                            ContentExperiment.workspace_id == workspace_id).first()
    if not e:
        return None
    e.status = "RUNNING"; e.started_at = datetime.utcnow(); db.commit()
    _audit(db, workspace_id, "EXPERIMENT_STARTED", actor, {"experiment_id": str(e.id)})
    return e


def add_experiment_observation(db, workspace_id, eid, variant_id, metric, value):
    e = db.query(ContentExperiment).filter(ContentExperiment.id == eid,
                                            ContentExperiment.workspace_id == workspace_id).first()
    if not e or e.status != "RUNNING":
        return None, "experiment is not running"
    v = db.query(ExperimentVariant).filter(ExperimentVariant.id == variant_id,
                                            ExperimentVariant.experiment_id == e.id).first()
    if not v:
        return None, "variant not found"
    if metric != e.primary_metric:
        return None, "metric must match the primary metric"
    db.add(ExperimentObservation(id=new_uuid(), experiment_id=e.id, variant_id=v.id, metric=metric, value=float(value)))
    db.commit()
    return e, None


def complete_experiment(db, workspace_id, eid, actor):
    e = db.query(ContentExperiment).filter(ContentExperiment.id == eid,
                                            ContentExperiment.workspace_id == workspace_id).first()
    if not e:
        return None
    obs = db.query(ExperimentObservation).filter(ExperimentObservation.experiment_id == e.id).all()
    variants = db.query(ExperimentVariant).filter(ExperimentVariant.experiment_id == e.id).all()
    groups = {}
    for v in variants:
        groups[v.id] = [o.value for o in obs if o.variant_id == v.id]
    if len(groups) < 2 or any(len(g) == 0 for g in groups.values()):
        e.status = "COMPLETED"; e.result_summary = {"status": "INSUFFICIENT_DATA"}
        db.commit()
        return {"status": "INSUFFICIENT_DATA", "sample_size": len(obs)}
    ids = list(groups.keys())
    control = groups[ids[0]]; treatment = groups[ids[1]]
    diff = statistics.mean(treatment) - statistics.mean(control)
    n = len(control) + len(treatment)
    conf = "INSUFFICIENT_DATA" if n < 10 else ("LOW" if n < 30 else "MEDIUM")
    res = ExperimentResult(id=new_uuid(), experiment_id=e.id, metric=e.primary_metric,
                            control_mean=statistics.mean(control), treatment_mean=statistics.mean(treatment),
                            difference=diff, sample_size=n, confidence=conf,
                            conclusion="Observed difference. No statistical significance test is applied in this build.",
                            caveats=["Not a randomized platform-native test unless the platform provides one.",
                                     "Correlation is not causation."])
    db.add(res); e.status = "COMPLETED"; e.completed_at = datetime.utcnow()
    e.result_summary = {"control_mean": statistics.mean(control), "treatment_mean": statistics.mean(treatment),
                        "difference": diff, "sample_size": n, "confidence": conf}
    db.commit()
    _audit(db, workspace_id, "EXPERIMENT_COMPLETED", actor, {"experiment_id": str(e.id), "n": n})
    return {"status": "COMPLETED", "sample_size": n, "confidence": conf, "difference": diff}


def forecast(db, workspace_id, metric, publication_job_id=None, horizon_days=7):
    q = db.query(AnalyticsMetricObservation).filter(
        AnalyticsMetricObservation.workspace_id == workspace_id,
        AnalyticsMetricObservation.metric == metric)
    if publication_job_id:
        q = q.filter(AnalyticsMetricObservation.publication_job_id == publication_job_id)
    obs = q.order_by(AnalyticsMetricObservation.collected_at.asc()).all()
    run = AnalyticsForecastRun(id=new_uuid(), workspace_id=workspace_id,
                                publication_job_id=publication_job_id, metric=metric,
                                horizon_days=horizon_days, sample_size=len(obs),
                                training_start=obs[0].collected_at if obs else None,
                                training_end=obs[-1].collected_at if obs else None,
                                status="INSUFFICIENT_DATA")
    db.add(run); db.commit(); db.refresh(run)
    if len(obs) < 5:
        db.add(AnalyticsForecastPrediction(id=new_uuid(), forecast_run_id=run.id,
                                            limitations="At least 5 historical observations are required.",
                                            confidence="INSUFFICIENT_DATA"))
        db.commit()
        return {"forecast_id": str(run.id), "status": "INSUFFICIENT_DATA", "sample_size": len(obs)}
    values = [o.value for o in obs]
    # Transparent baseline: mean of the last 5 values, with a simple spread interval.
    base = statistics.mean(values[-5:])
    sd = statistics.pstdev(values[-5:]) if len(values) >= 2 else 0
    lower = max(0.0, base - 1.96 * sd)
    upper = base + 1.96 * sd
    run.status = "READY"
    db.add(AnalyticsForecastPrediction(id=new_uuid(), forecast_run_id=run.id,
                                        predicted_value=base, lower_bound=lower, upper_bound=upper,
                                        confidence="LOW" if len(values) < 10 else "MEDIUM",
                                        limitations="Moving-average baseline, not a guarantee. Evaluate against actual outcomes."))
    db.commit()
    _audit(db, workspace_id, "FORECAST_CREATED", "analytics-agent",
           {"forecast_id": str(run.id), "metric": metric, "n": len(values)})
    return {"forecast_id": str(run.id), "status": "READY", "predicted_value": base,
            "lower_bound": lower, "upper_bound": upper, "sample_size": len(values),
            "confidence": "LOW" if len(values) < 10 else "MEDIUM",
            "model": "moving_average_5", "model_version": "1"}


def list_forecasts(db, workspace_id):
    items = db.query(AnalyticsForecastRun).filter(
        AnalyticsForecastRun.workspace_id == workspace_id).order_by(
        AnalyticsForecastRun.created_at.desc()).all()
    out = []
    for r in items:
        p = db.query(AnalyticsForecastPrediction).filter(
            AnalyticsForecastPrediction.forecast_run_id == r.id).order_by(
            AnalyticsForecastPrediction.created_at.desc()).first()
        out.append({"id": str(r.id), "metric": r.metric, "status": r.status, "sample_size": r.sample_size,
                    "model": r.model_name, "model_version": r.model_version,
                    "predicted_value": p.predicted_value if p else None,
                    "lower_bound": p.lower_bound if p else None,
                    "upper_bound": p.upper_bound if p else None,
                    "confidence": p.confidence if p else None,
                    "limitations": p.limitations if p else None})
    return out


def reports(db, workspace_id):
    items = db.query(AnalyticsReport).filter(AnalyticsReport.workspace_id == workspace_id).order_by(
        AnalyticsReport.created_at.desc()).all()
    return [{"id": str(i.id), "type": i.report_type, "created_at": i.created_at.isoformat()} for i in items]


def generate_report(db, workspace_id, report_type, actor):
    r = AnalyticsReport(id=new_uuid(), workspace_id=workspace_id, report_type=report_type,
                         period_start=datetime.utcnow() - timedelta(days=7),
                         period_end=datetime.utcnow(),
                         content={"overview": overview(db, workspace_id),
                                  "insights": insights(db, workspace_id),
                                  "recommendations": list_recommendations(db, workspace_id)},
                         created_by=actor)
    db.add(r); db.commit(); db.refresh(r)
    _audit(db, workspace_id, "REPORT_GENERATED", actor, {"report_id": str(r.id), "type": report_type})
    return r


def alerts(db, workspace_id):
    items = db.query(AnalyticsAlert).filter(AnalyticsAlert.workspace_id == workspace_id).order_by(
        AnalyticsAlert.created_at.desc()).all()
    return [{"id": str(i.id), "type": i.alert_type, "metric": i.metric, "observed": i.observed_value,
             "baseline": i.baseline_value, "deviation": i.deviation, "description": i.explanation,
             "status": i.status} for i in items]


def acknowledge_alert(db, workspace_id, aid, actor):
    a = db.query(AnalyticsAlert).filter(AnalyticsAlert.id == aid,
                                         AnalyticsAlert.workspace_id == workspace_id).first()
    if not a:
        return None
    a.status = "ACKNOWLEDGED"; db.commit()
    _audit(db, workspace_id, "ALERT_ACKNOWLEDGED", actor, {"alert_id": str(a.id)})
    return a


def detect_anomalies(db, workspace_id):
    obs = latest_observations(db, workspace_id)
    views = {}
    for o in obs:
        if o.metric == "views":
            views.setdefault(o.platform, []).append(o)
    created = []
    for platform, items in views.items():
        if len(items) < 3:
            continue
        mean = statistics.mean([i.value for i in items])
        for i in items:
            if mean > 0 and i.value < mean * 0.4:
                a = AnalyticsAlert(id=new_uuid(), workspace_id=workspace_id, publication_job_id=i.publication_job_id,
                                   metric="views", alert_type="VIEW_DROP", observed_value=i.value,
                                   baseline_value=mean, deviation=(i.value - mean) / mean,
                                   explanation="Observed views are well below the platform baseline. This is not evidence of a platform penalty.")
                db.add(a); db.commit(); created.append(str(a.id))
    return {"created": len(created), "alert_ids": created}


def audit_events(db, workspace_id, limit=200):
    items = db.query(AnalyticsAuditEvent).filter(AnalyticsAuditEvent.workspace_id == workspace_id).order_by(
        AnalyticsAuditEvent.created_at.desc()).limit(limit).all()
    return [{"id": str(i.id), "event": i.event_type, "actor": i.actor_id,
             "detail": i.detail, "created_at": i.created_at.isoformat()} for i in items]
