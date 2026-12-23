def test_registry_lists_providers():
    from app.services.integration_registry import register_defaults, list_providers
    register_defaults()
    providers = {p["name"] for p in list_providers()}
    assert "openverse" in providers
    assert "storage" in providers


def test_registry_health_all():
    from app.services.integration_registry import register_defaults, health_all
    register_defaults()
    health = health_all()
    assert any(h.get("provider") == "openverse" for h in health)
