"""Real official-API publishing adapters (YouTube Data API v3, Instagram Graph API).

Both adapters fail closed when credentials or account tokens are missing.
They never simulate a successful upload. All uploads default to private or
platform-safe states unless policy metadata explicitly sets a visibility.
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta
from typing import Any, Dict

import httpx


class AdapterNotConfigured(Exception):
    pass


class AdapterError(Exception):
    pass


def _decrypt(value: str) -> str:
    from app.services.publishing import decrypt_token
    return decrypt_token(value)


def _encrypt(value: str) -> str:
    from app.services.publishing import encrypt_token
    return encrypt_token(value)


def _load_credential(job):
    from app.database import SessionLocal
    from app.models.publishing import EncryptedPlatformCredential, PlatformAccount
    db = SessionLocal()
    acct = db.query(PlatformAccount).filter(PlatformAccount.id == job.account_id).first()
    cred = db.query(EncryptedPlatformCredential).filter(
        EncryptedPlatformCredential.account_id == job.account_id).first()
    return db, acct, cred


def _youtube_token(db, acct, cred) -> str:
    token = _decrypt(cred.access_token_ciphertext)
    expired = cred.expires_at and cred.expires_at < datetime.utcnow() + timedelta(seconds=60)
    if expired and cred.refresh_token_ciphertext:
        client_id = os.getenv("YOUTUBE_CLIENT_ID")
        client_secret = os.getenv("YOUTUBE_CLIENT_SECRET")
        if not client_id or not client_secret:
            raise AdapterError("YouTube token expired and client credentials are not configured")
        r = httpx.post("https://oauth2.googleapis.com/token", data={
            "client_id": client_id, "client_secret": client_secret,
            "refresh_token": _decrypt(cred.refresh_token_ciphertext),
            "grant_type": "refresh_token",
        }, timeout=20)
        if r.status_code != 200:
            raise AdapterError(f"YouTube token refresh failed HTTP {r.status_code}")
        data = r.json()
        token = data.get("access_token")
        if not token:
            raise AdapterError("YouTube token refresh returned no access token")
        cred.access_token_ciphertext = _encrypt(token)
        cred.expires_at = datetime.utcnow() + timedelta(seconds=int(data.get("expires_in", 3600)))
        db.commit()
    return token


def youtube_upload(job, path, metadata: Dict[str, Any]) -> Dict[str, Any]:
    client_id = os.getenv("YOUTUBE_CLIENT_ID")
    client_secret = os.getenv("YOUTUBE_CLIENT_SECRET")
    if not client_id or not client_secret:
        raise AdapterNotConfigured("YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET are not configured")
    db, acct, cred = _load_credential(job)
    try:
        if not acct or acct.connection_status != "CONNECTED" or not cred:
            raise AdapterNotConfigured("YouTube account is not connected with a stored token")
        token = _youtube_token(db, acct, cred)
        title = (metadata.get("title") or "").strip()[:100]
        if not title:
            raise AdapterError("YouTube title is required")
        description = (metadata.get("description") or "")[:5000]
        tags = metadata.get("hashtags") or metadata.get("tags") or []
        body = {
            "snippet": {"title": title, "description": description, "tags": tags,
                        "categoryId": str(metadata.get("category_id", "22"))},
            "status": {"privacyStatus": metadata.get("privacy_status", "private"),
                       "selfDeclaredMadeForKids": False},
        }
        size = path.stat().st_size
        init = httpx.post(
            "https://www.googleapis.com/upload/youtube/v3/videos",
            params={"uploadType": "resumable", "part": "snippet,status"},
            headers={
                "Authorization": f"Bearer {token}", "Content-Type": "application/json",
                "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size),
            },
            json=body, timeout=30,
        )
        if init.status_code == 401:
            raise AdapterError("YouTube access token is invalid or expired")
        if init.status_code >= 400:
            raise AdapterError(f"YouTube upload init failed HTTP {init.status_code}: {init.text[:200]}")
        location = init.headers.get("Location")
        if not location:
            raise AdapterError("YouTube did not return a resumable upload URL")
        with path.open("rb") as f:
            upload = httpx.put(location, content=f, headers={
                "Content-Type": "video/mp4", "Content-Length": str(size)}, timeout=600)
        if upload.status_code not in (200, 201):
            raise AdapterError(f"YouTube upload failed HTTP {upload.status_code}: {upload.text[:200]}")
        data = upload.json() if upload.content else {}
        vid = data.get("id")
        if not vid:
            raise AdapterError("YouTube response did not include a video id")
        # Optional thumbnail (may be rejected for unverified channels; record but do not fail upload).
        thumb_error = None
        if metadata.get("thumbnail_path"):
            try:
                from app.services.media_storage import storage_root
                tp = storage_root() / metadata["thumbnail_path"]
                if tp.exists():
                    with tp.open("rb") as tf:
                        tr = httpx.post(
                            "https://www.googleapis.com/upload/youtube/v3/thumbnails/set",
                            params={"videoId": vid},
                            headers={"Authorization": f"Bearer {token}"},
                            files={"image": ("thumb.jpg", tf, "image/jpeg")}, timeout=60)
                    if tr.status_code >= 400:
                        thumb_error = f"thumbnail HTTP {tr.status_code}"
            except Exception as exc:
                thumb_error = str(exc)[:120]
        return {
            "upload_id": vid, "platform_job_id": vid, "status": "PUBLISHED",
            "publication_id": vid, "publication_url": f"https://www.youtube.com/watch?v={vid}",
            "visibility": body["status"]["privacyStatus"], "verified": True,
            "thumbnail_error": thumb_error, "raw": data,
        }
    finally:
        db.close()


def _instagram_token(acct, cred) -> str:
    return _decrypt(cred.access_token_ciphertext)


def instagram_upload(job, path, metadata: Dict[str, Any]) -> Dict[str, Any]:
    client_id = os.getenv("INSTAGRAM_CLIENT_ID")
    if not client_id:
        raise AdapterNotConfigured("INSTAGRAM_CLIENT_ID is not configured")
    db, acct, cred = _load_credential(job)
    try:
        if not acct or acct.connection_status != "CONNECTED" or not cred:
            raise AdapterNotConfigured("Instagram account is not connected with a stored token")
        token = _instagram_token(acct, cred)
        ig_user = metadata.get("instagram_user_id") or acct.platform_account_id
        caption = (metadata.get("description") or metadata.get("caption") or "")
        video_url = metadata.get("video_url")
        base = (os.getenv("INSTAGRAM_PUBLIC_BASE_URL") or "").rstrip("/")
        if not video_url and base:
            try:
                rel = path.relative_to(__import__("app.services.media_storage", fromlist=["storage_root"]).storage_root()).as_posix()
                video_url = f"{base}/{rel}"
            except Exception:
                video_url = None
        if not video_url:
            raise AdapterNotConfigured(
                "Instagram Graph API needs a publicly reachable video URL. Set INSTAGRAM_PUBLIC_BASE_URL or metadata.video_url.")
        graph = "https://graph.facebook.com/v21.0"
        create = httpx.post(f"{graph}/{ig_user}/media", data={
            "media_type": "REELS", "video_url": video_url, "caption": caption,
            "access_token": token}, timeout=60)
        if create.status_code >= 400:
            raise AdapterError(f"Instagram container create failed HTTP {create.status_code}: {create.text[:200]}")
        creation_id = create.json().get("id")
        if not creation_id:
            raise AdapterError("Instagram returned no container id")
        # Wait for processing.
        import time
        finished = False
        for _ in range(10):
            st = httpx.get(f"{graph}/{creation_id}", params={"fields": "status_code", "access_token": token}, timeout=30)
            if st.status_code == 200 and st.json().get("status_code") == "FINISHED":
                finished = True
                break
            if st.status_code == 200 and st.json().get("status_code") == "ERROR":
                raise AdapterError("Instagram container processing failed")
            time.sleep(3)
        if not finished:
            raise AdapterError("Instagram container did not finish processing in time")
        pub = httpx.post(f"{graph}/{ig_user}/media_publish", data={
            "creation_id": creation_id, "access_token": token}, timeout=60)
        if pub.status_code >= 400:
            raise AdapterError(f"Instagram publish failed HTTP {pub.status_code}: {pub.text[:200]}")
        media_id = pub.json().get("id")
        if not media_id:
            raise AdapterError("Instagram returned no published media id")
        return {
            "upload_id": creation_id, "platform_job_id": creation_id, "status": "PUBLISHED",
            "publication_id": media_id, "publication_url": metadata.get("permalink"),
            "verified": True, "raw": pub.json(),
        }
    finally:
        db.close()
