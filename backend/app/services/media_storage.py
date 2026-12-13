import os
import hashlib
import shutil
from pathlib import Path
from typing import BinaryIO


def storage_root() -> Path:
    root = os.getenv("MEDIA_STORAGE_ROOT", "media_storage")
    p = Path(root)
    if not p.is_absolute():
        p = Path(__file__).resolve().parents[2] / p
    p.mkdir(parents=True, exist_ok=True)
    return p


class LocalMediaStorage:
    def __init__(self, root: Path | None = None):
        self.root = root or storage_root()

    def _safe(self, key: str) -> Path:
        key = key.replace("\\", "/").lstrip("/")
        # prevent traversal
        parts = [p for p in key.split("/") if p and p not in (".", "..")]
        if not parts:
            raise ValueError("invalid storage key")
        return self.root.joinpath(*parts)

    def save(self, key: str, data: bytes) -> str:
        path = self._safe(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return key

    def save_fileobj(self, key: str, fileobj: BinaryIO, chunk_size: int = 1024 * 1024) -> str:
        path = self._safe(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        h = hashlib.sha256()
        with path.open("wb") as f:
            while True:
                chunk = fileobj.read(chunk_size)
                if not chunk:
                    break
                f.write(chunk)
                h.update(chunk)
        return key

    def get(self, key: str) -> Path:
        return self._safe(key)

    def delete(self, key: str) -> bool:
        path = self._safe(key)
        if path.exists():
            path.unlink()
            return True
        return False

    def exists(self, key: str) -> bool:
        return self._safe(key).exists()

    def get_metadata(self, key: str) -> dict:
        path = self._safe(key)
        if not path.exists():
            return {}
        return {"size": path.stat().st_size, "path": str(path)}

    def generate_signed_url(self, key: str, expires: int = 300) -> str:
        return f"/api/v1/media/files/{key}"

    def get_storage_usage(self, prefix: str = "") -> int:
        base = self._safe(prefix) if prefix else self.root
        total = 0
        for p in base.rglob("*"):
            if p.is_file():
                total += p.stat().st_size
        return total
