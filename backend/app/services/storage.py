"""Storage provider abstraction for CreatorOS AI.

Supports local filesystem (development) and S3-compatible object storage (production).
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import BinaryIO, Dict, Optional, Protocol, runtime_checkable

try:
    import boto3
    from botocore.exceptions import ClientError
except Exception:  # pragma: no cover - boto3 is optional at import time
    boto3 = None
    ClientError = Exception


@runtime_checkable
class StorageProvider(Protocol):
    def health_check(self) -> dict: ...
    def upload(self, file: BinaryIO, object_key: str, content_type: str | None = None) -> dict: ...
    def download(self, object_key: str, destination: str | Path) -> Path: ...
    def delete(self, object_key: str) -> bool: ...
    def exists(self, object_key: str) -> bool: ...
    def get_metadata(self, object_key: str) -> dict: ...
    def generate_signed_url(self, object_key: str, expires_in: int = 300) -> str: ...
    def get_usage(self) -> dict: ...


def _safe_key(key: str) -> str:
    key = key.replace("\\", "/").lstrip("/")
    parts = [p for p in key.split("/") if p and p not in (".", "..")]
    if not parts:
        raise ValueError("invalid storage key")
    return "/".join(parts)


class LocalStorageProvider:
    def __init__(self, root: str | Path | None = None):
        self.root = Path(root) if root else Path(os.getenv("MEDIA_STORAGE_ROOT", "media_storage"))
        if not self.root.is_absolute():
            self.root = Path(__file__).resolve().parents[2] / self.root
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        return self.root.joinpath(*_safe_key(key).split("/"))

    def health_check(self) -> dict:
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            probe = self.root / ".health"
            probe.write_text("ok")
            probe.unlink(missing_ok=True)
            return {"status": "ok", "provider": "local", "root": str(self.root)}
        except Exception as exc:
            return {"status": "error", "provider": "local", "detail": str(exc)}

    def upload(self, file: BinaryIO, object_key: str, content_type: str | None = None) -> dict:
        path = self._path(object_key)
        path.parent.mkdir(parents=True, exist_ok=True)
        h = hashlib.sha256()
        size = 0
        with path.open("wb") as f:
            while True:
                chunk = file.read(1024 * 1024)
                if not chunk:
                    break
                f.write(chunk)
                h.update(chunk)
                size += len(chunk)
        return {"key": _safe_key(object_key), "size": size, "checksum_sha256": h.hexdigest(), "content_type": content_type}

    def download(self, object_key: str, destination: str | Path) -> Path:
        src = self._path(object_key)
        if not src.exists():
            raise FileNotFoundError(object_key)
        dst = Path(destination)
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(src.read_bytes())
        return dst

    def delete(self, object_key: str) -> bool:
        path = self._path(object_key)
        if path.exists():
            path.unlink()
            return True
        return False

    def exists(self, object_key: str) -> bool:
        return self._path(object_key).exists()

    def get_metadata(self, object_key: str) -> dict:
        path = self._path(object_key)
        if not path.exists():
            return {}
        return {"key": _safe_key(object_key), "size": path.stat().st_size, "path": str(path)}

    def generate_signed_url(self, object_key: str, expires_in: int = 300) -> str:
        return f"/api/v1/media/files/{_safe_key(object_key)}"

    def get_usage(self) -> dict:
        total = 0
        count = 0
        for p in self.root.rglob("*"):
            if p.is_file():
                total += p.stat().st_size
                count += 1
        return {"provider": "local", "objects": count, "bytes": total}


class S3StorageProvider:
    def __init__(self):
        self.endpoint = os.getenv("S3_ENDPOINT", "")
        self.bucket = os.getenv("S3_BUCKET", "")
        self.access_key = os.getenv("S3_ACCESS_KEY", "")
        self.secret_key = os.getenv("S3_SECRET_KEY", "")
        self.region = os.getenv("S3_REGION", "us-east-1")
        self._client = None

    def _configured(self) -> bool:
        return bool(self.bucket and self.access_key and self.secret_key)

    def _get_client(self):
        if self._client is not None:
            return self._client
        if boto3 is None:
            raise RuntimeError("boto3 not installed")
        if not self._configured():
            raise RuntimeError("S3 storage not configured")
        self._client = boto3.client(
            "s3",
            endpoint_url=self.endpoint or None,
            aws_access_key_id=self.access_key,
            aws_secret_access_key=self.secret_key,
            region_name=self.region,
        )
        return self._client

    def health_check(self) -> dict:
        if not self._configured():
            return {"status": "NOT_CONFIGURED", "provider": "s3"}
        try:
            c = self._get_client()
            c.head_bucket(Bucket=self.bucket)
            return {"status": "ok", "provider": "s3", "bucket": self.bucket}
        except Exception as exc:
            return {"status": "error", "provider": "s3", "detail": str(exc)}

    def upload(self, file: BinaryIO, object_key: str, content_type: str | None = None) -> dict:
        key = _safe_key(object_key)
        c = self._get_client()
        h = hashlib.sha256()
        data = file.read()
        h.update(data)
        extra = {}
        if content_type:
            extra["ContentType"] = content_type
        c.put_object(Bucket=self.bucket, Key=key, Body=data, **extra)
        return {"key": key, "size": len(data), "checksum_sha256": h.hexdigest(), "content_type": content_type}

    def download(self, object_key: str, destination: str | Path) -> Path:
        key = _safe_key(object_key)
        c = self._get_client()
        dst = Path(destination)
        dst.parent.mkdir(parents=True, exist_ok=True)
        c.download_file(self.bucket, key, str(dst))
        return dst

    def delete(self, object_key: str) -> bool:
        key = _safe_key(object_key)
        c = self._get_client()
        try:
            c.delete_object(Bucket=self.bucket, Key=key)
            return True
        except Exception:
            return False

    def exists(self, object_key: str) -> bool:
        key = _safe_key(object_key)
        c = self._get_client()
        try:
            c.head_object(Bucket=self.bucket, Key=key)
            return True
        except ClientError:
            return False

    def get_metadata(self, object_key: str) -> dict:
        key = _safe_key(object_key)
        c = self._get_client()
        try:
            resp = c.head_object(Bucket=self.bucket, Key=key)
            return {"key": key, "size": resp.get("ContentLength", 0), "content_type": resp.get("ContentType")}
        except Exception:
            return {}

    def generate_signed_url(self, object_key: str, expires_in: int = 300) -> str:
        key = _safe_key(object_key)
        c = self._get_client()
        return c.generate_presigned_url("get_object", Params={"Bucket": self.bucket, "Key": key}, ExpiresIn=expires_in)

    def get_usage(self) -> dict:
        # S3 does not provide cheap total usage; report NOT_AVAILABLE unless configured with metrics
        if not self._configured():
            return {"provider": "s3", "status": "NOT_CONFIGURED"}
        return {"provider": "s3", "status": "usage_requires_cloudwatch"}


def get_storage_provider() -> StorageProvider:
    provider = os.getenv("STORAGE_PROVIDER", "local").lower()
    if provider in ("s3", "minio", "r2"):
        return S3StorageProvider()
    return LocalStorageProvider()
