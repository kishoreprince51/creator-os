"""Optional agent observability.

Creator OS can run without Langfuse or OpenTelemetry. When credentials are
missing, all calls become no-ops and events are written to the application log.
"""

from __future__ import annotations

import logging
import os
import time
from contextlib import contextmanager
from typing import Any, Dict, Optional

logger = logging.getLogger("creatoros.observability")


class ObservabilityService:
    def __init__(self):
        self.langfuse_public_key = os.getenv("LANGFUSE_PUBLIC_KEY", "")
        self.langfuse_secret_key = os.getenv("LANGFUSE_SECRET_KEY", "")
        self.langfuse_host = os.getenv("LANGFUSE_HOST", "http://localhost:3000")
        self.otel_enabled = os.getenv("OTEL_ENABLED", "false").lower() == "true"
        self._langfuse = None
        if self.langfuse_public_key and self.langfuse_secret_key:
            try:
                from langfuse import Langfuse
                self._langfuse = Langfuse(
                    public_key=self.langfuse_public_key,
                    secret_key=self.langfuse_secret_key,
                    host=self.langfuse_host,
                )
            except Exception as exc:
                logger.warning("Langfuse is not available: %s", exc)
                self._langfuse = None

    @property
    def enabled(self) -> bool:
        return self._langfuse is not None or self.otel_enabled

    @contextmanager
    def span(self, name: str, metadata: Optional[Dict[str, Any]] = None, parent_id: Optional[str] = None):
        start = time.perf_counter()
        trace_id = None
        try:
            if self._langfuse is not None:
                trace = self._langfuse.trace(name=name, metadata=metadata or {}, id=parent_id)
                trace_id = getattr(trace, "id", None)
            yield {"trace_id": trace_id}
        except Exception:
            raise
        finally:
            elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
            logger.info("span=%s duration_ms=%s metadata=%s", name, elapsed_ms, metadata or {})
            if self._langfuse is not None:
                try:
                    self._langfuse.flush()
                except Exception:
                    pass

    def record_agent_event(self, agent: str, task_id: Optional[str], workflow_id: Optional[str],
                           model: Optional[str], success: bool, detail: Optional[Dict[str, Any]] = None):
        payload = {
            "agent": agent,
            "task_id": task_id,
            "workflow_id": workflow_id,
            "model": model,
            "success": success,
            "detail": detail or {},
        }
        logger.info("agent_event=%s", payload)
        if self._langfuse is not None:
            try:
                self._langfuse.event(name="agent_event", metadata=payload)
                self._langfuse.flush()
            except Exception as exc:
                logger.warning("Langfuse event failed: %s", exc)

    def health(self) -> Dict[str, Any]:
        return {
            "enabled": self.enabled,
            "langfuse_configured": bool(self.langfuse_public_key and self.langfuse_secret_key),
            "otel_enabled": self.otel_enabled,
        }


observability = ObservabilityService()
