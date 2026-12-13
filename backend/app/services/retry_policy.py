import time
from datetime import datetime, timedelta, timezone


def is_retryable(error_code: str | None, error_message: str | None = None) -> bool:
    permanent = {"INVALID_INPUT", "UNAUTHORIZED", "NOT_FOUND", "NOT_IMPLEMENTED", "PERMISSION_DENIED"}
    if error_code in permanent:
        return False
    return True


def backoff_seconds(retry_count: int) -> int:
    # exponential: 2^retry_count seconds, capped 60
    return min(2 ** retry_count, 60)


def next_run_at(retry_count: int) -> datetime:
    return datetime.now(timezone.utc) + timedelta(seconds=backoff_seconds(retry_count))
