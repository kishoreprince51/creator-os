import os


def test_observability_disabled_by_default(monkeypatch):
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY", raising=False)
    monkeypatch.delenv("LANGFUSE_SECRET_KEY", raising=False)
    from app.services.observability import ObservabilityService
    service = ObservabilityService()
    assert service.enabled is False
    assert service.health()["langfuse_configured"] is False
