import json
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models import (
    ResearchRun, ResearchSource, ResearchQuery, ResearchFinding,
    Repository, RepositoryEvaluation, ResearchReport, ResearchEvidence,
    ModelCatalog,
)
from app.models.base import new_uuid
from app.connectors.github import GitHubConnector
from app.connectors.huggingface import HuggingFaceConnector
from app.connectors.arxiv import ArxivConnector
from app.connectors.community import StackExchangeConnector, RedditConnector, XConnector, DiscordConnector
from app.services.audit import record_audit
from app.services.notifications import create_notification


CONNECTOR_FACTORIES = {
    "github": GitHubConnector,
    "huggingface": HuggingFaceConnector,
    "arxiv": ArxivConnector,
    "stackexchange": StackExchangeConnector,
    "reddit": RedditConnector,
    "x": XConnector,
    "discord": DiscordConnector,
}


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _date_str(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d")


def ensure_sources(db: Session, workspace_id: str) -> List[ResearchSource]:
    existing = {s.connector_type: s for s in db.query(ResearchSource).filter(ResearchSource.workspace_id == workspace_id).all()}
    defaults = [
        ("GitHub", "github", "https://api.github.com", "github", False, "https://docs.github.com/en/site-policy/github-terms/github-terms-of-service"),
        ("Hugging Face", "huggingface", "https://huggingface.co", "huggingface", False, "https://huggingface.co/terms-of-service"),
        ("arXiv", "arxiv", "https://arxiv.org", "arxiv", False, "https://arxiv.org/help/api/index"),
        ("Stack Exchange", "stackexchange", "https://api.stackexchange.com", "stackexchange", False, "https://stackexchange.com/legal/terms-of-service"),
        ("Reddit", "reddit", "https://www.reddit.com", "reddit", True, "https://www.reddit.com/policies/data-api-terms"),
        ("X", "x", "https://api.twitter.com", "x", True, "https://developer.x.com/en/developer-terms/agreement-and-policy"),
        ("Discord", "discord", "https://discord.com", "discord", True, "https://discord.com/developers/docs/policies-and-agreements/developer-policy"),
    ]
    out = []
    for name, ctype, base, conn, authreq, terms in defaults:
        if ctype in existing:
            out.append(existing[ctype])
            continue
        s = ResearchSource(
            id=new_uuid(), workspace_id=workspace_id, name=name, source_type=ctype,
            base_url=base, connector_type=conn, access_method="rest",
            authentication_required=authreq, terms_url=terms, enabled=True,
        )
        db.add(s)
        db.commit()
        db.refresh(s)
        out.append(s)
    return out


def _connector(name: str):
    cls = CONNECTOR_FACTORIES.get(name)
    return cls() if cls else None


def run_research(db: Session, workspace_id: str, research_type: str, query: str,
                 days: int = 30, initiated_by: Optional[str] = None,
                 project_id: Optional[str] = None) -> ResearchRun:
    now = datetime.now(timezone.utc)
    date_from = now - timedelta(days=days)
    run = ResearchRun(
        id=new_uuid(), workspace_id=workspace_id, initiated_by=initiated_by,
        project_id=project_id, research_type=research_type, query=query,
        date_from=date_from.isoformat(), date_to=now.isoformat(),
        status="PLANNING", started_at=_utcnow_iso(),
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    sources = ensure_sources(db, workspace_id)
    source_by_type = {s.connector_type: s for s in sources}

    # SOURCE_SELECTION / COLLECTING
    run.status = "COLLECTING"
    db.commit()

    findings_created = 0
    repos_seen = set()

    # GitHub
    gh_source = source_by_type.get("github")
    if gh_source and gh_source.enabled:
        conn = _connector("github")
        st = conn.health_check()
        if st.available:
            gh_source.last_success_at = _utcnow_iso()
            # created search
            q_created = f"{query} created:>={_date_str(date_from)}"
            rq = ResearchQuery(id=new_uuid(), research_run_id=run.id, source_id=gh_source.id,
                               query_text=q_created, search_window=f"last_{days}_days", execution_status="RUNNING")
            db.add(rq); db.commit()
            res = conn.search(q_created, sort="stars", order="desc", per_page=20)
            if res.success:
                rq.execution_status = "COMPLETED"; rq.result_count = len(res.data.get("items", [])); db.commit()
                for item in res.data.get("items", []):
                    norm = conn.normalize(item)
                    _store_github_finding(db, run, gh_source, norm, "created")
                    findings_created += 1
                    repos_seen.add(norm["full_name"])
            else:
                rq.execution_status = "FAILED"; db.commit()
                gh_source.last_error = res.error

            # updated search
            q_updated = f"{query} pushed:>={_date_str(date_from)}"
            rq2 = ResearchQuery(id=new_uuid(), research_run_id=run.id, source_id=gh_source.id,
                                query_text=q_updated, search_window=f"last_{days}_days", execution_status="RUNNING")
            db.add(rq2); db.commit()
            res2 = conn.search(q_updated, sort="updated", order="desc", per_page=20)
            if res2.success:
                rq2.execution_status = "COMPLETED"; rq2.result_count = len(res2.data.get("items", [])); db.commit()
                for item in res2.data.get("items", []):
                    norm = conn.normalize(item)
                    _store_github_finding(db, run, gh_source, norm, "updated")
                    findings_created += 1
                    repos_seen.add(norm["full_name"])
            else:
                rq2.execution_status = "FAILED"; db.commit()
        else:
            gh_source.last_error = st.reason

    # Hugging Face (models)
    hf_source = source_by_type.get("huggingface")
    if hf_source and hf_source.enabled:
        conn = _connector("huggingface")
        st = conn.health_check()
        if st.available:
            hf_source.last_success_at = _utcnow_iso()
            rq = ResearchQuery(id=new_uuid(), research_run_id=run.id, source_id=hf_source.id,
                               query_text=query, search_window=f"last_{days}_days", execution_status="RUNNING")
            db.add(rq); db.commit()
            res = conn.search(query, limit=20)
            if res.success:
                rq.execution_status = "COMPLETED"; rq.result_count = len(res.data or []); db.commit()
                for item in (res.data or []):
                    norm = conn.normalize(item)
                    _store_model(db, hf_source, norm)
                    f = ResearchFinding(
                        id=new_uuid(), research_run_id=run.id, source_id=hf_source.id,
                        external_id=norm.get("model_id"), title=norm.get("model_id") or "model",
                        canonical_url=norm.get("model_url"), author=norm.get("owner"),
                        published_at=None, updated_at=norm.get("last_modified"), retrieved_at=_utcnow_iso(),
                        content_summary=norm.get("description"), evidence_type="model",
                        confidence="MEDIUM", relevance_score=0.5, raw_metadata=item,
                        deduplication_key=f"hf:{norm.get('model_id')}",
                    )
                    db.add(f); db.commit()
                    findings_created += 1
            else:
                rq.execution_status = "FAILED"; hf_source.last_error = res.error; db.commit()
        else:
            hf_source.last_error = st.reason

    # arXiv
    ax_source = source_by_type.get("arxiv")
    if ax_source and ax_source.enabled:
        conn = _connector("arxiv")
        st = conn.health_check()
        if st.available:
            ax_source.last_success_at = _utcnow_iso()
            rq = ResearchQuery(id=new_uuid(), research_run_id=run.id, source_id=ax_source.id,
                               query_text=query, search_window=f"last_{days}_days", execution_status="RUNNING")
            db.add(rq); db.commit()
            res = conn.search(query, max_results=10)
            if res.success:
                rq.execution_status = "COMPLETED"; rq.result_count = len(res.data or []); db.commit()
                for item in (res.data or []):
                    norm = conn.normalize(item)
                    f = ResearchFinding(
                        id=new_uuid(), research_run_id=run.id, source_id=ax_source.id,
                        external_id=norm.get("external_id"), title=norm.get("title"),
                        canonical_url=norm.get("canonical_url"), author=norm.get("author"),
                        published_at=norm.get("published_at"), updated_at=norm.get("updated_at"),
                        retrieved_at=_utcnow_iso(), content_summary=norm.get("content_summary"),
                        evidence_type="paper", confidence="MEDIUM", relevance_score=0.5,
                        raw_metadata=item, deduplication_key=f"arxiv:{norm.get('external_id')}",
                    )
                    db.add(f); db.commit()
                    findings_created += 1
                    # evidence
                    ev = ResearchEvidence(id=new_uuid(), finding_id=f.id, evidence_url=norm.get("canonical_url") or "",
                                          evidence_type="paper", excerpt=(norm.get("content_summary") or "")[:500],
                                          retrieved_at=_utcnow_iso(), verification_status="UNVERIFIED")
                    db.add(ev); db.commit()
            else:
                rq.execution_status = "FAILED"; ax_source.last_error = res.error; db.commit()
        else:
            ax_source.last_error = st.reason

    # Community: StackExchange (public)
    se_source = source_by_type.get("stackexchange")
    if se_source and se_source.enabled:
        conn = _connector("stackexchange")
        st = conn.health_check()
        if st.available:
            se_source.last_success_at = _utcnow_iso()
            rq = ResearchQuery(id=new_uuid(), research_run_id=run.id, source_id=se_source.id,
                               query_text=query, search_window=f"last_{days}_days", execution_status="RUNNING")
            db.add(rq); db.commit()
            res = conn.search(query, pagesize=10)
            if res.success:
                rq.execution_status = "COMPLETED"; rq.result_count = len(res.data or []); db.commit()
                for item in (res.data or []):
                    norm = conn.normalize(item)
                    f = ResearchFinding(
                        id=new_uuid(), research_run_id=run.id, source_id=se_source.id,
                        external_id=norm.get("external_id"), title=norm.get("title"),
                        canonical_url=norm.get("canonical_url"), author=norm.get("author"),
                        published_at=None, updated_at=None, retrieved_at=_utcnow_iso(),
                        content_summary=norm.get("content_summary"), evidence_type="community",
                        confidence="LOW", relevance_score=0.3, raw_metadata=item,
                        deduplication_key=f"se:{norm.get('external_id')}",
                    )
                    db.add(f); db.commit()
                    findings_created += 1
            else:
                rq.execution_status = "FAILED"; se_source.last_error = res.error; db.commit()
        else:
            se_source.last_error = st.reason

    # Reddit/X/Discord: only if configured; record status
    for ctype in ("reddit", "x", "discord"):
        src = source_by_type.get(ctype)
        if src and src.enabled:
            conn = _connector(ctype)
            st = conn.health_check()
            if not st.available:
                src.last_error = st.reason
                db.commit()

    # Dedup + evaluation (repositories)
    _dedup_findings(db, run.id)
    _evaluate_repositories(db, run.id)

    # Report
    run.status = "REPORT_GENERATION"
    db.commit()
    _generate_report(db, run, findings_created, repos_seen)

    run.status = "COMPLETED"
    run.completed_at = _utcnow_iso()
    run.summary = f"Research completed: {findings_created} findings, {len(repos_seen)} repositories."
    db.commit()

    record_audit(db, workspace_id, "researcher", "RESEARCH_RUN_COMPLETED", actor_id=initiated_by,
                 resource_type="research_run", resource_id=run.id,
                 details={"findings": findings_created, "repos": len(repos_seen)})
    create_notification(db, workspace_id, "Research completed", run.summary, category="research",
                        reference_type="research_run", reference_id=run.id)
    return run


def _store_github_finding(db: Session, run: ResearchRun, source: ResearchSource, norm: Dict[str, Any], kind: str):
    # upsert repository
    repo = db.query(Repository).filter(Repository.full_name == norm["full_name"]).first()
    if not repo:
        repo = Repository(
            id=new_uuid(), external_id=norm.get("external_id"), full_name=norm["full_name"],
            owner=norm.get("owner"), url=norm["url"], description=norm.get("description"),
            created_at_source=norm.get("created_at_source"), updated_at_source=norm.get("updated_at_source"),
            pushed_at_source=norm.get("pushed_at_source"), license_metadata=norm.get("license_metadata", {}),
            primary_language=norm.get("primary_language"), stars=norm.get("stars", 0),
            forks=norm.get("forks", 0), topics=norm.get("topics", []),
        )
        db.add(repo); db.commit(); db.refresh(repo)
    else:
        repo.updated_at_source = norm.get("updated_at_source") or repo.updated_at_source
        repo.pushed_at_source = norm.get("pushed_at_source") or repo.pushed_at_source
        repo.stars = norm.get("stars", repo.stars)
        repo.forks = norm.get("forks", repo.forks)
        db.commit()

    f = ResearchFinding(
        id=new_uuid(), research_run_id=run.id, source_id=source.id,
        external_id=norm.get("external_id"), title=norm["full_name"],
        canonical_url=norm["url"], author=norm.get("owner"),
        published_at=norm.get("created_at_source"), updated_at=norm.get("updated_at_source"),
        retrieved_at=_utcnow_iso(), content_summary=norm.get("description"),
        evidence_type="repository", confidence="MEDIUM", relevance_score=0.5,
        raw_metadata=norm, deduplication_key=f"gh:{norm['full_name']}",
    )
    db.add(f); db.commit()
    ev = ResearchEvidence(id=new_uuid(), finding_id=f.id, evidence_url=norm["url"],
                          evidence_type="repository", excerpt=(norm.get("description") or "")[:500],
                          retrieved_at=_utcnow_iso(), verification_status="UNVERIFIED")
    db.add(ev); db.commit()


def _store_model(db: Session, source: ResearchSource, norm: Dict[str, Any]):
    mid = norm.get("model_id")
    if not mid:
        return
    existing = db.query(ModelCatalog).filter(ModelCatalog.model_id == mid).first()
    if existing:
        existing.last_modified = norm.get("last_modified") or existing.last_modified
        db.commit()
        return
    m = ModelCatalog(
        id=new_uuid(), source_id=source.id, model_id=mid, model_url=norm["model_url"],
        owner=norm.get("owner"), description=norm.get("description"),
        pipeline_tag=norm.get("pipeline_tag"), library_name=norm.get("library_name"),
        license_metadata=norm.get("license_metadata", {}), model_size=norm.get("model_size"),
        hardware_requirements=norm.get("hardware_requirements", {}),
        last_modified=norm.get("last_modified"), evaluation_status="UNREVIEWED",
    )
    db.add(m); db.commit()


def _dedup_findings(db: Session, run_id: str):
    findings = db.query(ResearchFinding).filter(ResearchFinding.research_run_id == run_id).all()
    seen = set()
    for f in findings:
        key = f.deduplication_key
        if key in seen:
            db.delete(f)
        else:
            seen.add(key)
    db.commit()


def _score_repo(repo: Repository) -> RepositoryEvaluation:
    # heuristic transparent scoring
    relevance = 15.0 if any(k in (repo.description or "").lower() for k in ["video", "audio", "ai", "agent"]) else 8.0
    maintenance = 10.0 if repo.pushed_at_source else 5.0
    lic = repo.license_metadata or {}
    license_score = 12.0 if lic.get("spdx_id") or lic.get("key") else 3.0
    capability = 10.0 if repo.description else 5.0
    documentation = 5.0
    security = 5.0
    hardware = 5.0
    integration = 3.0
    total = relevance + maintenance + license_score + capability + documentation + security + hardware + integration
    if total >= 70:
        rec = "ADOPT"
    elif total >= 55:
        rec = "ADAPT"
    elif total >= 40:
        rec = "RESEARCH_ONLY"
    else:
        rec = "NEEDS_REVIEW"
    if not (lic.get("spdx_id") or lic.get("key")):
        rec = "NEEDS_REVIEW"
    reasoning = f"relevance={relevance}, maintenance={maintenance}, license={license_score}, capability={capability}"
    return RepositoryEvaluation(
        id=new_uuid(), repository_id=repo.id, research_run_id=None,
        relevance_score=relevance, maintenance_score=maintenance, license_score=license_score,
        capability_score=capability, documentation_score=documentation, security_score=security,
        hardware_score=hardware, integration_score=integration, total_score=total,
        recommendation=rec, reasoning=reasoning, reviewer="researcher", reviewed_at=_utcnow_iso(),
    )


def _evaluate_repositories(db: Session, run_id: str):
    findings = db.query(ResearchFinding).filter(ResearchFinding.research_run_id == run_id, ResearchFinding.evidence_type == "repository").all()
    seen = set()
    for f in findings:
        repo = db.query(Repository).filter(Repository.full_name == f.title).first()
        if not repo or repo.id in seen:
            continue
        seen.add(repo.id)
        ev = _score_repo(repo)
        ev.research_run_id = run_id
        db.add(ev)
        db.commit()


def _generate_report(db: Session, run: ResearchRun, findings_count: int, repos: set):
    findings = db.query(ResearchFinding).filter(ResearchFinding.research_run_id == run.id).all()
    evals = db.query(RepositoryEvaluation).filter(RepositoryEvaluation.research_run_id == run.id).all()
    report = ResearchReport(
        id=new_uuid(), workspace_id=run.workspace_id, research_run_id=run.id,
        title=f"Research Report: {run.query}",
        executive_summary=f"Found {findings_count} findings across {len(repos)} repositories.",
        findings=[{"id": str(f.id), "title": f.title, "url": f.canonical_url, "confidence": f.confidence} for f in findings],
        recommendations=[{"repo": e.repository_id and str(e.repository_id), "recommendation": e.recommendation, "score": e.total_score} for e in evals],
        limitations=["Search limited by API access and query coverage.", "Community connectors may require credentials."],
        generated_at=_utcnow_iso(), approval_status="PENDING",
    )
    db.add(report); db.commit()
    return report
