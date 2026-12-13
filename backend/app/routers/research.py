from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional
import uuid
import re
from datetime import datetime, timezone

from app.database import get_db
from app.deps import get_current_user, get_workspace_id, require_boss
from app.models import ResearchRun, ResearchFinding, ResearchReport, ResearchSource, Repository, RepositoryEvaluation, ModelCatalog
from app.services.researcher import run_research, ensure_sources
from app.services.audit import record_audit

router = APIRouter(prefix="/research", tags=["research"])


@router.post("/runs")
def create_run(payload: dict, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    research_type = payload.get("research_type", "github_research")
    query = payload.get("query") or payload.get("topic") or "AI video generation"
    days = int(payload.get("days", 30))
    project_id = payload.get("project_id")
    run = run_research(db, workspace_id, research_type, query, days=days, initiated_by=str(current_user.id), project_id=project_id)
    return {"run_id": str(run.id), "status": run.status, "summary": run.summary}


@router.get("/runs")
def list_runs(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    q = db.query(ResearchRun).filter(ResearchRun.workspace_id == workspace_id)
    total = q.count()
    items = q.order_by(ResearchRun.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {"items": [{"id": str(r.id), "research_type": r.research_type, "query": r.query, "status": r.status, "date_from": r.date_from, "date_to": r.date_to, "summary": r.summary, "started_at": r.started_at, "completed_at": r.completed_at} for r in items], "total": total, "page": page, "page_size": page_size}


@router.get("/runs/{run_id}")
def get_run(run_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    r = db.query(ResearchRun).filter(ResearchRun.id == run_id, ResearchRun.workspace_id == workspace_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Run not found")
    findings = db.query(ResearchFinding).filter(ResearchFinding.research_run_id == run_id).all()
    return {
        "id": str(r.id), "research_type": r.research_type, "query": r.query, "status": r.status,
        "date_from": r.date_from, "date_to": r.date_to, "summary": r.summary,
        "findings": [{"id": str(f.id), "title": f.title, "url": f.canonical_url, "confidence": f.confidence, "relevance_score": f.relevance_score, "evidence_type": f.evidence_type} for f in findings],
    }


@router.post("/runs/{run_id}/cancel")
def cancel_run(run_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    r = db.query(ResearchRun).filter(ResearchRun.id == run_id, ResearchRun.workspace_id == workspace_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Run not found")
    r.status = "CANCELLED"
    db.commit()
    return {"id": str(r.id), "status": r.status}


@router.get("/github/search")
def github_search(q: str = Query(...), days: int = Query(30), created: bool = Query(True), db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    from app.connectors.github import GitHubConnector
    conn = GitHubConnector()
    from datetime import datetime, timedelta
    date_from = (datetime.now(timezone.utc) if False else __import__("datetime").datetime.now(__import__("datetime").timezone.utc)) - timedelta(days=days)
    date_str = date_from.strftime("%Y-%m-%d")
    qualifier = "created" if created else "pushed"
    query = f"{q} {qualifier}:>={date_str}"
    res = conn.search(query, sort="stars", order="desc", per_page=20)
    if not res.success:
        raise HTTPException(status_code=502, detail=res.error)
    items = [conn.normalize(i) for i in res.data.get("items", [])]
    return {"query": query, "items": items, "total_count": res.data.get("total_count", 0)}


@router.get("/github/repositories/{owner}/{repo}")
def github_repo(owner: str, repo: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", owner) or not re.fullmatch(r"[A-Za-z0-9_.-]+", repo):
        raise HTTPException(status_code=400, detail="Invalid repository identifier")
    from app.connectors.github import GitHubConnector
    conn = GitHubConnector()
    res = conn.fetch_details(f"{owner}/{repo}")
    if not res.success:
        raise HTTPException(status_code=502, detail=res.error)
    return res.data


@router.post("/github/repositories/{owner}/{repo}/evaluate")
def evaluate_repo(owner: str, repo: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", owner) or not re.fullmatch(r"[A-Za-z0-9_.-]+", repo):
        raise HTTPException(status_code=400, detail="Invalid repository identifier")
    from app.connectors.github import GitHubConnector
    from app.services.researcher import _store_github_finding
    conn = GitHubConnector()
    res = conn.fetch_details(f"{owner}/{repo}")
    if not res.success:
        raise HTTPException(status_code=502, detail=res.error)
    norm = conn.normalize(res.data["repo"])
    # upsert repository
    from app.models import Repository
    r = db.query(Repository).filter(Repository.full_name == norm["full_name"]).first()
    if not r:
        r = Repository(id=uuid.uuid4(), external_id=norm.get("external_id"), full_name=norm["full_name"], owner=norm.get("owner"), url=norm["url"], description=norm.get("description"), created_at_source=norm.get("created_at_source"), updated_at_source=norm.get("updated_at_source"), pushed_at_source=norm.get("pushed_at_source"), license_metadata=norm.get("license_metadata", {}), primary_language=norm.get("primary_language"), stars=norm.get("stars", 0), forks=norm.get("forks", 0), topics=norm.get("topics", []))
        db.add(r); db.commit(); db.refresh(r)
    from app.services.researcher import _score_repo
    ev = _score_repo(r)
    ev.research_run_id = None
    db.add(ev); db.commit()
    return {"repository": norm["full_name"], "total_score": ev.total_score, "recommendation": ev.recommendation, "reasoning": ev.reasoning}


@router.get("/models/search")
def models_search(q: str = Query(...), limit: int = Query(20), db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    from app.connectors.huggingface import HuggingFaceConnector
    conn = HuggingFaceConnector()
    res = conn.search(q, limit=limit)
    if not res.success:
        raise HTTPException(status_code=502, detail=res.error)
    items = [conn.normalize(i) for i in (res.data or [])]
    return {"items": items}


@router.get("/models/{model_id:path}")
def model_detail(model_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    from app.connectors.huggingface import HuggingFaceConnector
    conn = HuggingFaceConnector()
    res = conn.fetch_details(model_id)
    if not res.success:
        raise HTTPException(status_code=502, detail=res.error)
    return res.data


@router.get("/papers/search")
def papers_search(q: str = Query(...), limit: int = Query(10), db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    from app.connectors.arxiv import ArxivConnector
    conn = ArxivConnector()
    res = conn.search(q, max_results=limit)
    if not res.success:
        raise HTTPException(status_code=502, detail=res.error)
    items = [conn.normalize(i) for i in (res.data or [])]
    return {"items": items}


@router.get("/findings")
def list_findings(run_id: Optional[str] = None, page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200), db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    q = db.query(ResearchFinding).join(ResearchRun, ResearchFinding.research_run_id == ResearchRun.id).filter(ResearchRun.workspace_id == workspace_id)
    if run_id:
        q = q.filter(ResearchFinding.research_run_id == run_id)
    total = q.count()
    items = q.order_by(ResearchFinding.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {"items": [{"id": str(f.id), "title": f.title, "url": f.canonical_url, "confidence": f.confidence, "relevance_score": f.relevance_score, "evidence_type": f.evidence_type, "run_id": str(f.research_run_id)} for f in items], "total": total, "page": page, "page_size": page_size}


@router.get("/reports")
def list_reports(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    items = db.query(ResearchReport).filter(ResearchReport.workspace_id == workspace_id).order_by(ResearchReport.created_at.desc()).all()
    return [{"id": str(r.id), "title": r.title, "approval_status": r.approval_status, "generated_at": r.generated_at} for r in items]


@router.get("/reports/{report_id}")
def get_report(report_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    r = db.query(ResearchReport).filter(ResearchReport.id == report_id, ResearchReport.workspace_id == workspace_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Report not found")
    return {"id": str(r.id), "title": r.title, "executive_summary": r.executive_summary, "findings": r.findings, "recommendations": r.recommendations, "limitations": r.limitations, "generated_at": r.generated_at, "approval_status": r.approval_status}


@router.get("/sources")
def list_sources(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    ensure_sources(db, workspace_id)
    items = db.query(ResearchSource).filter(ResearchSource.workspace_id == workspace_id).all()
    from app.connectors.base import BaseConnector
    result = []
    for s in items:
        conn = None
        try:
            from app.services.researcher import CONNECTOR_FACTORIES
            cls = CONNECTOR_FACTORIES.get(s.connector_type)
            conn = cls() if cls else None
        except Exception:
            conn = None
        status = conn.health_check() if conn else None
        result.append({
            "id": str(s.id), "name": s.name, "source_type": s.source_type, "connector_type": s.connector_type,
            "enabled": s.enabled, "authentication_required": s.authentication_required,
            "terms_url": s.terms_url, "last_error": s.last_error,
            "available": status.available if status else False,
            "authenticated": status.authenticated if status else False,
            "status_reason": status.reason if status else "no connector",
        })
    return result


@router.post("/sources/{source_id}/test")
def test_source(source_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    s = db.query(ResearchSource).filter(ResearchSource.id == source_id, ResearchSource.workspace_id == workspace_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Source not found")
    from app.services.researcher import CONNECTOR_FACTORIES
    cls = CONNECTOR_FACTORIES.get(s.connector_type)
    if not cls:
        return {"available": False, "reason": "no connector"}
    conn = cls()
    st = conn.health_check()
    s.last_verified_at = datetime.now(timezone.utc).isoformat()
    if st.available:
        s.last_success_at = s.last_verified_at
        s.last_error = None
    else:
        s.last_error = st.reason
    db.commit()
    return {"available": st.available, "authenticated": st.authenticated, "reason": st.reason, "capabilities": st.capabilities}
