import base64
import hashlib
import json
import os
import secrets
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode

import httpx
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.orm import Session

from app.config import settings
from app.models import (
    PlatformAccount, EncryptedPlatformCredential, OAuthAuthorizationSession,
    PublishingCampaign, PublishingCampaignDestination, PublishingJob, PublishingJobEvent,
    PublishingUploadSession, PublishingMetadataSnapshot, PublishingSchedule,
    PublishingPlatformResult, PublishingVerificationRun, PublishingAuditEvent,
    DestinationAccountEligibility,
)
from app.models.base import new_uuid
from app.services.media_storage import storage_root
from app.services import release as release_service
from app.services.notifications import create_notification

PLATFORMS = {
    "youtube": {
        "name": "YouTube", "docs": "https://developers.google.com/youtube/data/reference/rest/v3/videos/insert",
        "api_version": "Data API v3", "scopes": ["https://www.googleapis.com/auth/youtube.upload"],
        "account_type": "YouTube channel", "app_review": "Google Cloud OAuth consent screen",
        "capability": "REQUIRES_MANUAL_CONFIGURATION",
        "modes": ["PUBLISH_NOW", "SCHEDULE", "INTERNAL_DRAFT"],
        "title_limit": 100, "description_limit": 5000,
    },
    "instagram": {
        "name": "Instagram", "docs": "https://developers.facebook.com/docs/instagram-platform/content-publishing",
        "api_version": "Instagram Graph API", "scopes": ["instagram_business_basic", "instagram_business_content_publish"],
        "account_type": "Instagram professional account",
        "app_review": "Meta App Review for accounts you do not manage",
        "capability": "REQUIRES_APP_REVIEW",
        "modes": ["PUBLISH_NOW", "SCHEDULE", "INTERNAL_DRAFT"],
        "title_limit": 0, "description_limit": 2200,
    },
    "tiktok": {
        "name": "TikTok", "docs": "https://developers.tiktok.com/docs/en/content-posting-api-get-started",
        "api_version": "Content Posting API v2", "scopes": ["video.publish", "video.upload"],
        "account_type": "TikTok creator account",
        "app_review": "TikTok app audit required for public Direct Post",
        "capability": "REQUIRES_APP_REVIEW",
        "modes": ["PUBLISH_NOW", "SCHEDULE", "DRAFT_UPLOAD"],
        "title_limit": 0, "description_limit": 2200,
    },
}


def capabilities():
    out = []
    for key, p in PLATFORMS.items():
        configured = bool(os.getenv(f"{key.upper()}_CLIENT_ID") and os.getenv(f"{key.upper()}_CLIENT_SECRET"))
        out.append({"platform": key, "name": p["name"], "docs": p["docs"], "api_version": p["api_version"],
                    "scopes": p["scopes"], "account_type": p["account_type"], "app_review": p["app_review"],
                    "capability": "SUPPORTED_REQUIRES_MANUAL_CONFIGURATION" if configured else "REQUIRES_MANUAL_CONFIGURATION",
                    "credentials_configured": configured, "modes": p["modes"],
                    "real_upload_tested": False})
    return out


def _fernet():
    digest = hashlib.sha256(settings.SECRET_KEY.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_token(value):
    return _fernet().encrypt(value.encode()).decode()


def decrypt_token(value):
    return _fernet().decrypt(value.encode()).decode()


def _audit(db, workspace_id, campaign_id, job_id, event_type, actor, detail):
    db.add(PublishingAuditEvent(id=new_uuid(), workspace_id=workspace_id, campaign_id=campaign_id,
                                 job_id=job_id, event_type=event_type, actor_id=actor, detail=detail))
    db.commit()


def _event(db, job, previous, new, event_type, detail=None):
    job.state = new; job.updated_at = datetime.utcnow()
    db.add(PublishingJobEvent(id=new_uuid(), job_id=job.id, previous_state=previous, new_state=new,
                               event_type=event_type, detail=detail or {}))
    db.commit()


def connect_url(workspace_id, platform, redirect_uri, db):
    platform = platform.lower()
    if platform not in PLATFORMS:
        return None, "unsupported platform"
    client_id = os.getenv(f"{platform.upper()}_CLIENT_ID")
    if not client_id:
        return {"status": "NOT_CONFIGURED", "platform": platform,
                "missing": [f"{platform.upper()}_CLIENT_ID", f"{platform.upper()}_CLIENT_SECRET"],
                "docs": PLATFORMS[platform]["docs"]}, None
    state = secrets.token_urlsafe(32)
    s = OAuthAuthorizationSession(id=new_uuid(), workspace_id=workspace_id, platform=platform, state=state,
                                   redirect_uri=redirect_uri, expires_at=datetime.utcnow() + timedelta(minutes=10))
    db.add(s); db.commit()
    if platform == "youtube":
        base = "https://accounts.google.com/o/oauth2/v2/auth"
        params = {"client_id": client_id, "redirect_uri": redirect_uri, "response_type": "code",
                  "scope": "https://www.googleapis.com/auth/youtube.upload", "access_type": "offline",
                  "prompt": "consent", "state": state}
    elif platform == "instagram":
        base = "https://www.facebook.com/v21.0/dialog/oauth"
        params = {"client_id": client_id, "redirect_uri": redirect_uri, "response_type": "code",
                  "scope": ",".join(PLATFORMS[platform]["scopes"]), "state": state}
    else:
        base = "https://www.tiktok.com/v2/auth/authorize/"
        params = {"client_key": client_id, "redirect_uri": redirect_uri, "response_type": "code",
                  "scope": ",".join(PLATFORMS[platform]["scopes"]), "state": state}
    return {"status": "AUTH_URL", "url": f"{base}?{urlencode(params)}", "state": state}, None


def oauth_callback(db, workspace_id, platform, code, state):
    s = db.query(OAuthAuthorizationSession).filter(OAuthAuthorizationSession.state == state,
                                                    OAuthAuthorizationSession.workspace_id == workspace_id).first()
    if not s or s.status != "PENDING":
        return None, "invalid or used state"
    if s.expires_at and s.expires_at < datetime.utcnow():
        return None, "authorization session expired"
    client_id = os.getenv(f"{platform.upper()}_CLIENT_ID")
    client_secret = os.getenv(f"{platform.upper()}_CLIENT_SECRET")
    if not client_id or not client_secret:
        return None, "platform credentials are not configured"
    token_url = {"youtube": "https://oauth2.googleapis.com/token",
                 "instagram": "https://graph.facebook.com/v21.0/oauth/access_token",
                 "tiktok": "https://open.tiktokapis.com/v2/oauth/token/"}[platform]
    data = {"client_id": client_id, "client_secret": client_secret, "code": code, "redirect_uri": s.redirect_uri,
            "grant_type": "authorization_code"}
    try:
        r = httpx.post(token_url, data=data, timeout=20)
        r.raise_for_status()
        tokens = r.json()
    except Exception as e:
        s.status = "FAILED"; db.commit()
        return None, f"token exchange failed: {e}"
    access = tokens.get("access_token")
    if not access:
        return None, "token response did not contain an access token"
    acct = PlatformAccount(id=new_uuid(), workspace_id=workspace_id, platform=platform,
                            platform_account_id=tokens.get("open_id") or tokens.get("user_id") or "unknown",
                            display_name=platform, connection_status="CONNECTED",
                            granted_scopes=PLATFORMS[platform]["scopes"],
                            capability_status="TOKEN_STORED_UNVERIFIED", last_checked_at=datetime.utcnow(),
                            connected_by="oauth")
    db.add(acct); db.commit(); db.refresh(acct)
    db.add(EncryptedPlatformCredential(id=new_uuid(), account_id=acct.id,
                                        access_token_ciphertext=encrypt_token(access),
                                        refresh_token_ciphertext=encrypt_token(tokens["refresh_token"]) if tokens.get("refresh_token") else None,
                                        expires_at=datetime.utcnow() + timedelta(seconds=int(tokens.get("expires_in", 3600)))))
    s.status = "COMPLETED"
    db.commit()
    _audit(db, workspace_id, None, None, "OAUTH_CONNECTED", "oauth", {"platform": platform, "account_id": str(acct.id)})
    return acct, None


def disconnect(db, workspace_id, account_id, actor):
    a = db.query(PlatformAccount).filter(PlatformAccount.id == account_id,
                                          PlatformAccount.workspace_id == workspace_id).first()
    if not a:
        return None
    a.connection_status = "DISCONNECTED"; db.commit()
    db.query(EncryptedPlatformCredential).filter(EncryptedPlatformCredential.account_id == a.id).delete()
    db.commit()
    _audit(db, workspace_id, None, None, "ACCOUNT_DISCONNECTED", actor, {"platform": a.platform})
    return a


def list_accounts(db, workspace_id):
    items = db.query(PlatformAccount).filter(PlatformAccount.workspace_id == workspace_id).all()
    return [{"id": str(a.id), "platform": a.platform, "platform_account_id": a.platform_account_id,
             "display_name": a.display_name, "account_type": a.account_type,
             "connection_status": a.connection_status, "granted_scopes": a.granted_scopes,
             "token_expires_at": a.token_expires_at.isoformat() if a.token_expires_at else None,
             "capability_status": a.capability_status, "last_error": a.last_error} for a in items]


def validate_metadata(platform, metadata):
    p = PLATFORMS.get(platform)
    if not p:
        return ["unsupported platform"]
    errors = []
    title = metadata.get("title") or ""
    desc = metadata.get("description") or metadata.get("caption") or ""
    if platform == "youtube" and not title.strip():
        errors.append("YouTube title is required")
    if len(title) > p["title_limit"] and p["title_limit"]:
        errors.append(f"title exceeds {p['title_limit']} characters")
    if len(desc) > p["description_limit"]:
        errors.append(f"description exceeds {p['description_limit']} characters")
    return errors


def create_campaign(db, workspace_id, actor, project_id, asset_id, asset_version, checksum,
                    clearance_id, name, destinations, storage_reference=None):
    if not destinations:
        return None, "at least one destination is required"
    campaign = PublishingCampaign(id=new_uuid(), workspace_id=workspace_id, project_id=project_id,
                                   asset_id=asset_id, asset_version=asset_version, checksum=checksum,
                                   storage_reference=storage_reference,
                                   clearance_id=clearance_id, name=name, status="DRAFT", created_by=actor)
    db.add(campaign); db.commit(); db.refresh(campaign)
    errors = []
    for d in destinations:
        platform = d["platform"].lower()
        acct = db.query(PlatformAccount).filter(PlatformAccount.id == d["account_id"],
                                                 PlatformAccount.workspace_id == workspace_id).first()
        if not acct:
            errors.append(f"account not found for {platform}")
            continue
        if acct.connection_status != "CONNECTED":
            errors.append(f"{platform} account is {acct.connection_status}")
        meta_errors = validate_metadata(platform, d.get("metadata") or {})
        if meta_errors:
            errors.extend([f"{platform}: {e}" for e in meta_errors])
        cd = PublishingCampaignDestination(id=new_uuid(), campaign_id=campaign.id, account_id=acct.id,
                                            platform=platform, mode=d.get("mode", "PUBLISH_NOW"),
                                            scheduled_for=d.get("scheduled_for"), timezone=d.get("timezone", "UTC"),
                                            metadata_snapshot=d.get("metadata") or {})
        db.add(cd); db.commit()
        digest = hashlib.sha256(json.dumps(d.get("metadata") or {}, sort_keys=True).encode()).hexdigest()
        db.add(PublishingMetadataSnapshot(id=new_uuid(), campaign_destination_id=cd.id, platform=platform,
                                           metadata_json=d.get("metadata") or {}, metadata_checksum=digest))
    db.commit()
    if errors:
        campaign.status = "INVALID"; db.commit()
        return campaign, "; ".join(errors)
    _audit(db, workspace_id, campaign.id, None, "CAMPAIGN_CREATED", actor, {"destinations": len(destinations)})
    return campaign, None


def approve_campaign(db, workspace_id, campaign_id, actor):
    c = db.query(PublishingCampaign).filter(PublishingCampaign.id == campaign_id,
                                             PublishingCampaign.workspace_id == workspace_id).first()
    if not c:
        return None, "campaign not found"
    if c.status == "INVALID":
        return None, "campaign has validation errors"
    c.status = "APPROVED"; c.updated_at = datetime.utcnow(); db.commit()
    _audit(db, workspace_id, c.id, None, "CAMPAIGN_APPROVED", actor, {})
    return c, None


def _adapter(platform):
    return ADAPTERS.get(platform.lower())


class PlatformNotConfigured(Exception):
    pass


class AdapterResult(dict):
    pass


class BaseAdapter:
    platform = "base"

    def upload(self, job, path, metadata):
        raise PlatformNotConfigured("Platform credentials and adapter are not configured")

    def status(self, job):
        raise PlatformNotConfigured("Platform status check is not configured")


class UnconfiguredAdapter(BaseAdapter):
    def __init__(self, platform):
        self.platform = platform

    def upload(self, job, path, metadata):
        raise PlatformNotConfigured(f"{self.platform} OAuth credentials are not configured")


class YouTubeAdapter(BaseAdapter):
    platform = "youtube"
    # A real resumable upload needs authorized OAuth credentials. This adapter fails closed
    # until those credentials exist; it never simulates a successful upload.
    def upload(self, job, path, metadata):
        if not os.getenv("YOUTUBE_CLIENT_ID"):
            raise PlatformNotConfigured("YOUTUBE_CLIENT_ID and account token are not configured")
        raise PlatformNotConfigured("YouTube upload integration is not enabled in this deployment")


class InstagramAdapter(BaseAdapter):
    platform = "instagram"

    def upload(self, job, path, metadata):
        if not os.getenv("INSTAGRAM_CLIENT_ID"):
            raise PlatformNotConfigured("INSTAGRAM_CLIENT_ID is not configured")
        raise PlatformNotConfigured("Instagram publishing is not enabled in this deployment")


class TikTokAdapter(BaseAdapter):
    platform = "tiktok"

    def upload(self, job, path, metadata):
        if not os.getenv("TIKTOK_CLIENT_ID"):
            raise PlatformNotConfigured("TIKTOK_CLIENT_ID is not configured")
        raise PlatformNotConfigured("TikTok publishing is not enabled in this deployment")


ADAPTERS = {"youtube": YouTubeAdapter(), "instagram": InstagramAdapter(), "tiktok": TikTokAdapter()}


def _sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def run_job(db, job_id, actor="publishing-agent"):
    job = db.query(PublishingJob).filter(PublishingJob.id == job_id).first()
    if not job:
        return None
    if job.state in ("PUBLISHED", "CANCELLED"):
        return job
    _event(db, job, job.state, "AUTHORIZING", "AUTHORIZATION_STARTED")
    acct = db.query(PlatformAccount).filter(PlatformAccount.id == job.account_id).first()
    destination_account = acct.platform_account_id if acct else str(job.account_id)
    auth = release_service.authorization_check(db, job.workspace_id, job.asset_id, job.asset_version,
                                                 job.checksum, job.platform, destination_account)
    job.authorization_id = auth["authorization_id"]
    if not auth["authorized"]:
        job.error_code = "AUTHORIZATION_DENIED"
        job.error_details = "; ".join(auth["blockers"])
        _event(db, job, "AUTHORIZING", "BLOCKED", "AUTHORIZATION_DENIED", {"blockers": auth["blockers"]})
        _audit(db, job.workspace_id, job.campaign_id, job.id, "JOB_BLOCKED", actor, {"blockers": auth["blockers"]})
        create_notification(db, job.workspace_id, "Publishing blocked",
                            f"{job.platform}: {job.error_details}", level="warning", category="publishing",
                            reference_type="publishing_job", reference_id=job.id)
        return job

    _event(db, job, "AUTHORIZING", "PREPARING_MEDIA", "MEDIA_CHECK_STARTED")
    cred = db.query(EncryptedPlatformCredential).filter(EncryptedPlatformCredential.account_id == job.account_id).first() if acct else None
    if not acct or acct.connection_status != "CONNECTED" or not cred:
        job.error_code = "ACCOUNT_NOT_CONNECTED"
        _event(db, job, "PREPARING_MEDIA", "FAILED", "ACCOUNT_NOT_CONNECTED")
        return job
    # The render path is resolved through the stored output reference on the Phase 10 job
    # when present; otherwise this service requires an explicit storage reference.
    path = storage_root() / (job.storage_reference or f"release/{job.asset_id}")
    if not path.exists():
        job.error_code = "MEDIA_NOT_FOUND"
        job.error_details = str(path)
        _event(db, job, "PREPARING_MEDIA", "FAILED", "MEDIA_NOT_FOUND")
        return job
    actual = _sha256(path)
    if actual != job.checksum:
        job.error_code = "CHECKSUM_MISMATCH"
        _event(db, job, "PREPARING_MEDIA", "BLOCKED", "CHECKSUM_MISMATCH")
        return job

    adapter = _adapter(job.platform)
    snap = db.query(PublishingMetadataSnapshot).filter(PublishingMetadataSnapshot.job_id == job.id).order_by(PublishingMetadataSnapshot.created_at.desc()).first()
    meta = snap.metadata_json if snap and snap.metadata_json else {}
    _event(db, job, "PREPARING_MEDIA", "UPLOADING", "UPLOAD_STARTED")
    try:
        result = adapter.upload(job, path, meta)
    except PlatformNotConfigured as e:
        job.error_code = "NOT_CONFIGURED"; job.error_details = str(e)
        _event(db, job, "UPLOADING", "FAILED", "NOT_CONFIGURED", {"error": str(e)})
        _audit(db, job.workspace_id, job.campaign_id, job.id, "JOB_FAILED", actor, {"error": str(e)})
        return job
    except Exception as e:
        job.error_code = "UPLOAD_ERROR"; job.error_details = str(e)
        _event(db, job, "UPLOADING", "FAILED", "UPLOAD_ERROR", {"error": str(e)})
        return job

    job.upload_id = result.get("upload_id")
    job.platform_job_id = result.get("platform_job_id")
    _event(db, job, "UPLOADING", "UPLOAD_COMPLETE", "UPLOAD_COMPLETE", result)
    if result.get("draft"):
        _event(db, job, "UPLOAD_COMPLETE", "DRAFT_UPLOADED", "DRAFT_UPLOADED")
        return job
    _event(db, job, "UPLOAD_COMPLETE", "PROCESSING", "PROCESSING_STARTED")
    status = result.get("status", "PROCESSING")
    if status == "PUBLISHED" and result.get("publication_id"):
        job.publication_id = result["publication_id"]
        job.publication_url = result.get("publication_url")
        job.platform_state = "PUBLISHED"
        db.add(PublishingPlatformResult(id=new_uuid(), job_id=job.id, platform=job.platform,
                                         publication_id=job.publication_id, publication_url=job.publication_url,
                                         visibility=result.get("visibility"), published_at=datetime.utcnow(),
                                         raw_response=result, verified="true" if result.get("verified") else "false"))
        db.add(PublishingVerificationRun(id=new_uuid(), job_id=job.id, platform=job.platform,
                                          status="PUBLISHED", detail=result))
        _event(db, job, "PROCESSING", "VERIFYING", "VERIFICATION_STARTED")
        _event(db, job, "VERIFYING", "PUBLISHED", "PUBLICATION_CONFIRMED", result)
        _audit(db, job.workspace_id, job.campaign_id, job.id, "PUBLISHED", actor,
               {"publication_id": job.publication_id, "platform": job.platform})
        create_notification(db, job.workspace_id, "Video published",
                            f"{job.platform} publication confirmed.", level="info", category="publishing",
                            reference_type="publishing_job", reference_id=job.id)
    else:
        job.platform_state = status
        _event(db, job, "PROCESSING", "AWAITING_USER_ACTION", "PROCESSING",
               {"platform_state": status, "note": "Publication not confirmed."})
    return job


def submit_campaign(db, workspace_id, campaign_id, actor="boss"):
    c = db.query(PublishingCampaign).filter(PublishingCampaign.id == campaign_id,
                                             PublishingCampaign.workspace_id == workspace_id).first()
    if not c:
        return None, "campaign not found"
    if c.status != "APPROVED":
        return None, "campaign must be approved before submit"
    dests = db.query(PublishingCampaignDestination).filter(PublishingCampaignDestination.campaign_id == c.id).all()
    jobs = []
    for d in dests:
        existing = db.query(PublishingJob).filter(PublishingJob.campaign_id == c.id,
                                                   PublishingJob.destination_id == d.id).first()
        if existing:
            jobs.append(existing); continue
        key = f"{c.id}:{d.id}:{c.checksum}"
        job = PublishingJob(id=new_uuid(), workspace_id=workspace_id, campaign_id=c.id, destination_id=d.id,
                             platform=d.platform, account_id=d.account_id, asset_id=c.asset_id,
                             asset_version=c.asset_version, checksum=c.checksum,
                             storage_reference=c.storage_reference, clearance_id=c.clearance_id,
                             idempotency_key=hashlib.sha256(key.encode()).hexdigest(),
                             mode=d.mode, state="QUEUED")
        db.add(job); db.commit(); db.refresh(job)
        db.add(PublishingMetadataSnapshot(id=new_uuid(), job_id=job.id, platform=d.platform,
                                           metadata_json=d.metadata_snapshot or {}))
        db.commit()
        if d.mode == "SCHEDULE" and d.scheduled_for:
            db.add(PublishingSchedule(id=new_uuid(), workspace_id=workspace_id, job_id=job.id,
                                       scheduled_for=d.scheduled_for, timezone=d.timezone or "UTC"))
            db.commit()
            _event(db, job, "QUEUED", "QUEUED", "SCHEDULED", {"scheduled_for": d.scheduled_for.isoformat()})
        else:
            run_job(db, job.id, actor)
        jobs.append(job)
    c.status = "PUBLISHING"; db.commit()
    recompute_campaign(db, c)
    return c, jobs


def recompute_campaign(db, campaign):
    jobs = db.query(PublishingJob).filter(PublishingJob.campaign_id == campaign.id).all()
    if not jobs:
        campaign.status = "DRAFT"
    elif all(j.state in ("PUBLISHED", "DRAFT_UPLOADED") for j in jobs):
        campaign.status = "COMPLETED"
    elif any(j.state in ("PUBLISHED", "DRAFT_UPLOADED") for j in jobs) and any(j.state in ("FAILED", "BLOCKED", "CANCELLED") for j in jobs):
        campaign.status = "PARTIAL"
    elif any(j.state in ("FAILED", "BLOCKED", "CANCELLED") for j in jobs):
        campaign.status = "FAILED"
    elif all(j.state == "PUBLISHED" for j in jobs):
        campaign.status = "COMPLETED"
    else:
        campaign.status = "PUBLISHING"
    campaign.updated_at = datetime.utcnow(); db.commit()


def run_scheduler(db):
    now = datetime.utcnow()
    due = db.query(PublishingSchedule).filter(PublishingSchedule.status == "PENDING",
                                              PublishingSchedule.scheduled_for <= now).all()
    started = []
    for s in due:
        s.status = "RUNNING"; s.locked_by = "scheduler"; s.locked_at = now; db.commit()
        job = db.query(PublishingJob).filter(PublishingJob.id == s.job_id).first()
        if job and job.state == "QUEUED":
            run_job(db, job.id, "scheduler")
            s.status = "DONE"
        else:
            s.status = "SKIPPED"
        db.commit()
        if job:
            campaign = db.query(PublishingCampaign).filter(PublishingCampaign.id == job.campaign_id).first()
            if campaign:
                recompute_campaign(db, campaign)
        started.append(str(s.id))
    return {"processed": len(started), "schedules": started}


def retry_job(db, workspace_id, job_id, actor):
    j = db.query(PublishingJob).filter(PublishingJob.id == job_id, PublishingJob.workspace_id == workspace_id).first()
    if not j:
        return None, "job not found"
    if j.state not in ("FAILED", "BLOCKED", "UNKNOWN_STATUS"):
        return None, f"job is {j.state}"
    if j.retry_count >= j.max_retries:
        return None, "retry limit reached"
    j.retry_count += 1
    _event(db, j, j.state, "RETRY_WAIT", "RETRY_SCHEDULED")
    run_job(db, j.id, actor)
    return j, None


def cancel_job(db, workspace_id, job_id, actor):
    j = db.query(PublishingJob).filter(PublishingJob.id == job_id, PublishingJob.workspace_id == workspace_id).first()
    if not j:
        return None, "job not found"
    if j.state not in ("CREATED", "QUEUED", "RETRY_WAIT", "BLOCKED"):
        return None, f"job cannot be cancelled from {j.state}"
    _event(db, j, j.state, "CANCELLED", "CANCELLED")
    s = db.query(PublishingSchedule).filter(PublishingSchedule.job_id == j.id,
                                             PublishingSchedule.status == "PENDING").first()
    if s:
        s.status = "CANCELLED"; db.commit()
    return j, None


def verify_job(db, workspace_id, job_id):
    j = db.query(PublishingJob).filter(PublishingJob.id == job_id, PublishingJob.workspace_id == workspace_id).first()
    if not j:
        return None
    if j.state == "PUBLISHED" and j.publication_id:
        return {"status": "PUBLISHED", "publication_id": j.publication_id, "url": j.publication_url,
                "verified": True, "note": "Verified from stored platform result."}
    return {"status": "UNKNOWN_STATUS", "publication_id": None, "url": None, "verified": False,
            "note": "No platform confirmation is stored. Do not treat this as published."}


def list_campaigns(db, workspace_id):
    items = db.query(PublishingCampaign).filter(PublishingCampaign.workspace_id == workspace_id).order_by(PublishingCampaign.created_at.desc()).all()
    return [campaign_dict(db, c) for c in items]


def campaign_dict(db, c):
    jobs = db.query(PublishingJob).filter(PublishingJob.campaign_id == c.id).all()
    return {"id": str(c.id), "name": c.name, "project_id": c.project_id, "asset_id": c.asset_id,
            "asset_version": c.asset_version, "checksum": c.checksum, "clearance_id": c.clearance_id,
            "status": c.status,
            "jobs": [job_dict(j) for j in jobs]}


def job_dict(j):
    return {"id": str(j.id), "platform": j.platform, "account_id": str(j.account_id), "asset_id": j.asset_id,
            "state": j.state, "mode": j.mode, "publication_id": j.publication_id,
            "publication_url": j.publication_url, "platform_state": j.platform_state,
            "error_code": j.error_code, "error": j.error_details, "retry_count": j.retry_count,
            "updated_at": j.updated_at.isoformat()}


def dashboard(db, workspace_id):
    campaigns = db.query(PublishingCampaign).filter(PublishingCampaign.workspace_id == workspace_id).all()
    jobs = db.query(PublishingJob).filter(PublishingJob.workspace_id == workspace_id).all()
    return {"campaigns": len(campaigns),
            "jobs": len(jobs),
            "published": len([j for j in jobs if j.state == "PUBLISHED"]),
            "failed": len([j for j in jobs if j.state == "FAILED"]),
            "blocked": len([j for j in jobs if j.state == "BLOCKED"]),
            "scheduled": len([j for j in jobs if j.mode == "SCHEDULE" and j.state == "QUEUED"]),
            "draft_uploads": len([j for j in jobs if j.state == "DRAFT_UPLOADED"]),
            "processing": len([j for j in jobs if j.state in ("PROCESSING", "VERIFYING", "UPLOAD_COMPLETE")]),
            "unknown_status": len([j for j in jobs if j.state == "UNKNOWN_STATUS"]),
            "not_configured": len([j for j in jobs if j.error_code == "NOT_CONFIGURED"])}
