import os
from typing import Tuple

MAX_BYTES = int(os.getenv("MEDIA_MAX_UPLOAD_BYTES", str(500 * 1024 * 1024)))

ALLOWED_EXTENSIONS = {
    ".mp4", ".mov", ".mkv", ".webm", ".avi",
    ".mp3", ".wav", ".aac", ".flac", ".m4a", ".ogg",
    ".jpg", ".jpeg", ".png", ".webp",
}

MIME_BY_EXT = {
    ".mp4": "video/mp4", ".mov": "video/quicktime", ".mkv": "video/x-matroska",
    ".webm": "video/webm", ".avi": "video/x-msvideo",
    ".mp3": "audio/mpeg", ".wav": "audio/wav", ".aac": "audio/aac",
    ".flac": "audio/flac", ".m4a": "audio/mp4", ".ogg": "audio/ogg",
    ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp",
}


def validate_size(size: int) -> None:
    if size <= 0:
        raise ValueError("empty file")
    if size > MAX_BYTES:
        raise ValueError(f"file exceeds maximum size {MAX_BYTES}")


def validate_extension(filename: str) -> str:
    ext = os.path.splitext(filename.lower())[1]
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"unsupported extension {ext}")
    return ext


def detect_mime(data: bytes, ext: str) -> str:
    # basic magic byte checks
    if data.startswith(b"\x89PNG"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "image/webp"
    if data.startswith(b"RIFF"):
        return "audio/wav" if ext == ".wav" else "video/x-msvideo"
    if data.startswith(b"ID3") or data[:2] == b"\xff\xfb":
        return "audio/mpeg"
    if data[:4] == b"ftyp" or data[4:8] == b"ftyp":
        return "video/mp4"
    if data.startswith(b"\x1a\x45\xdf\xa3"):
        return "video/webm" if ext in (".webm",) else "video/x-matroska"
    return MIME_BY_EXT.get(ext, "application/octet-stream")


def validate_mime(data: bytes, ext: str) -> str:
    detected = detect_mime(data, ext)
    expected = MIME_BY_EXT.get(ext)
    if expected and detected not in (expected, "application/octet-stream"):
        # allow some flexibility
        if detected.split("/")[0] != expected.split("/")[0]:
            raise ValueError(f"mime mismatch: detected {detected}, expected {expected}")
    return detected or expected
