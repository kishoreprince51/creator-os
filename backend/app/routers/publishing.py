from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

from app.database import get_db
from app.deps import get_workspace_id, require_boss
from app.services import publishing as svc

router = APIRouter(prefix="/publishing", tags=["publishing"])


class ConnectBody(BaseModel):
    platform: str
    redirect_uri: str


class CampaignCreate(BaseModel):
    project_id: Optional[str] = None
    asset_id: str
    asset_version: int = 1
    checksum: str
    storage_reference: Optional[str] = None
    clearance_id: Optional[str] = None
    name: Optional[str] = None
    destinations: List[dict]


@router.get("/platforms")
def platforms():
    return svc.capabilities()


@router.get("/platforms/capabilities")
def platform_capabilities():
    return svc.capabilities()


@router.get("/accounts")
def accounts(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return svc.list_accounts(db, workspace_id)


@router.post("/accounts/connect")
def connect(body: ConnectBody, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id),
            current_user=Depends(require_boss)):
    r, err = svc.connect_url(workspace_id, body.platform, body.redirect_uri, db)
    if err:
        raise HTTPException(400, err)
    return r


@router.get("/accounts/callback")
def callback(platform: str, code: str, state: str, db: Session = Depends(get_db),
             workspace_id: str = Depends(get_workspace_id)):
    acct, err = svc.oauth_callback(db, workspace_id, platform, code, state)
    if err:
        raise HTTPException(400, err)
    return {"account_id": str(acct.id), "platform": acct.platform, "status": acct.connection_status}


@router.post("/accounts/{account_id}/reconnect")
def reconnect(account_id: str, body: ConnectBody, db: Session = Depends(get_db),
              workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    return connect(body, db, workspace_id, current_user)


@router.post("/accounts/{account_id}/disconnect")
def disconnect(account_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id),
               current_user=Depends(require_boss)):
    a = svc.disconnect(db, workspace_id, account_id, getattr(current_user, "email", "boss"))
    if not a:
        raise HTTPException(404, "account not found")
    return {"status": "DISCONNECTED"}


@router.get("/accounts/{account_id}/health")
def health(account_id: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    from app.models import PlatformAccount
    a = db.query(PlatformAccount).filter(PlatformAccount.id == account_id,
                                          PlatformAccount.workspace_id == workspace_id).first()
    if not a:
        raise HTTPException(404, "account not found")
    return {"platform": a.platform, "connection_status": a.connection_status,
            "capability_status": a.capability_status,
            "authorization": "CONFIGURED" if a.connection_status == "CONNECTED" else "NOT_CONFIGURED",
            "last_checked_at": a.last_checked_at.isoformat() if a.last_checked_at else None}


@router.post("/campaigns")
def create_campaign(body: CampaignCreate, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id),
                    current_user=Depends(require_boss)):
    c, err = svc.create_campaign(db, workspace_id, getattr(current_user, "email", "boss"), body.project_id,
                                  body.asset_id, body.asset_version, body.checksum, body.clearance_id,
                                  body.name, body.destinations, body.storage_reference)
    if not c:
        raise HTTPException(400, err)
    return {"id": str(c.id), "status": c.status, "error": err}


@router.get("/campaigns")
def campaigns(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return svc.list_campaigns(db, workspace_id)


@router.get("/campaigns/{cid}")
def campaign(cid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    from app.models import PublishingCampaign
    c = db.query(PublishingCampaign).filter(PublishingCampaign.id == cid,
                                             PublishingCampaign.workspace_id == workspace_id).first()
    if not c:
        raise HTTPException(404, "campaign not found")
    return svc.campaign_dict(db, c)


@router.post("/campaigns/{cid}/validate")
def validate(cid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    from app.models import PublishingCampaign, PublishingCampaignDestination
    c = db.query(PublishingCampaign).filter(PublishingCampaign.id == cid,
                                             PublishingCampaign.workspace_id == workspace_id).first()
    if not c:
        raise HTTPException(404, "campaign not found")
    dests = db.query(PublishingCampaignDestination).filter(PublishingCampaignDestination.campaign_id == c.id).all()
    errors = []
    for d in dests:
        errors.extend(svc.validate_metadata(d.platform, d.metadata_snapshot or {}))
    return {"valid": not errors and c.status != "INVALID", "errors": errors}


@router.post("/campaigns/{cid}/approve")
def approve(cid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id),
            current_user=Depends(require_boss)):
    c, err = svc.approve_campaign(db, workspace_id, cid, getattr(current_user, "email", "boss"))
    if err:
        raise HTTPException(403, err)
    return {"id": str(c.id), "status": c.status}


@router.post("/campaigns/{cid}/submit")
def submit(cid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id),
           current_user=Depends(require_boss)):
    c, jobs = svc.submit_campaign(db, workspace_id, cid, getattr(current_user, "email", "boss"))
    if not c:
        raise HTTPException(403, jobs)
    return {"campaign_id": str(c.id), "status": c.status, "jobs": [svc.job_dict(j) for j in jobs]}


@router.get("/jobs")
def jobs(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    from app.models import PublishingJob
    items = db.query(PublishingJob).filter(PublishingJob.workspace_id == workspace_id).order_by(PublishingJob.created_at.desc()).all()
    return [svc.job_dict(j) for j in items]


@router.get("/jobs/{jid}")
def job(jid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    from app.models import PublishingJob
    j = db.query(PublishingJob).filter(PublishingJob.id == jid,
                                        PublishingJob.workspace_id == workspace_id).first()
    if not j:
        raise HTTPException(404, "job not found")
    return svc.job_dict(j)


@router.post("/jobs/{jid}/retry")
def retry(jid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id),
          current_user=Depends(require_boss)):
    j, err = svc.retry_job(db, workspace_id, jid, getattr(current_user, "email", "boss"))
    if err:
        raise HTTPException(400, err)
    return svc.job_dict(j)


@router.post("/jobs/{jid}/cancel")
def cancel(jid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id),
           current_user=Depends(require_boss)):
    j, err = svc.cancel_job(db, workspace_id, jid, getattr(current_user, "email", "boss"))
    if err:
        raise HTTPException(400, err)
    return svc.job_dict(j)


@router.post("/jobs/{jid}/reconcile")
def reconcile(jid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return svc.verify_job(db, workspace_id, jid)


@router.get("/jobs/{jid}/status")
def job_status(jid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return svc.verify_job(db, workspace_id, jid)


@router.post("/jobs/{jid}/verify")
def verify(jid: str, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return svc.verify_job(db, workspace_id, jid)


@router.get("/calendar")
def calendar(year: int, month: int, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    """Month view of scheduled and published posts. Built from stored schedules only."""
    from app.models import PublishingSchedule, PublishingJob, PlatformAccount
    from datetime import datetime as _dt
    start = _dt(year, month, 1)
    end = _dt(year + (month == 12), (month % 12) + 1, 1)
    items = []
    rows = db.query(PublishingSchedule).filter(
        PublishingSchedule.workspace_id == workspace_id,
        PublishingSchedule.scheduled_for >= start,
        PublishingSchedule.scheduled_for < end,
    ).order_by(PublishingSchedule.scheduled_for.asc()).all()
    for s in rows:
        job = db.query(PublishingJob).filter(PublishingJob.id == s.job_id).first()
        acct = db.query(PlatformAccount).filter(PlatformAccount.id == job.account_id).first() if job else None
        items.append({
            "id": str(s.id), "job_id": str(s.job_id), "scheduled_for": s.scheduled_for.isoformat(),
            "timezone": s.timezone, "status": s.status, "job_state": job.state if job else None,
            "platform": job.platform if job else None, "account": acct.display_name if acct else None,
            "url": job.publication_url if job else None,
        })
    return {"year": year, "month": month, "items": items}


@router.get("/schedules")
def schedules(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    from app.models import PublishingSchedule
    items = db.query(PublishingSchedule).filter(PublishingSchedule.workspace_id == workspace_id).all()
    return [{"id": str(s.id), "job_id": str(s.job_id), "scheduled_for": s.scheduled_for.isoformat(),
             "timezone": s.timezone, "status": s.status} for s in items]


@router.post("/scheduler/run")
def scheduler_run(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id),
                  current_user=Depends(require_boss)):
    return svc.run_scheduler(db)


@router.get("/publications")
def publications(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    from app.models import PublishingPlatformResult, PublishingJob
    job_ids = [j.id for j in db.query(PublishingJob).filter(PublishingJob.workspace_id == workspace_id).all()]
    items = db.query(PublishingPlatformResult).filter(PublishingPlatformResult.job_id.in_(job_ids)).all() if job_ids else []
    return [{"id": str(p.id), "job_id": str(p.job_id), "platform": p.platform,
             "publication_id": p.publication_id, "url": p.publication_url, "verified": p.verified} for p in items]


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    return svc.dashboard(db, workspace_id)
