import httpx
import pytest


class FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


def test_openverse_search_returns_license_metadata(monkeypatch):
    payload = {"results": [{"id": "1", "title": "Cat", "url": "https://img", "creator": "Alice",
                            "license": "cc-by", "license_version": "4.0", "license_url": "https://lic",
                            "attribution": "Alice", "foreign_landing_url": "https://source"}]}
    monkeypatch.setattr("app.services.media_discovery.httpx.get", lambda *a, **k: FakeResponse(payload))
    from app.services.media_discovery import OpenverseAdapter
    results = OpenverseAdapter().search("image", "cat", page_size=1)
    assert len(results) == 1
    assert results[0].license == "cc-by"
    assert results[0].rights_status == "ALLOWED_WITH_ATTRIBUTION"


def test_openverse_nc_blocked_for_commercial(monkeypatch):
    payload = {"results": [{"id": "2", "title": "Dog", "url": "https://img", "license": "cc-by-nc"}]}
    monkeypatch.setattr("app.services.media_discovery.httpx.get", lambda *a, **k: FakeResponse(payload))
    from app.services.media_discovery import OpenverseAdapter
    results = OpenverseAdapter().search("image", "dog", commercial=True)
    assert results[0].rights_status == "BLOCKED"


def test_wikimedia_search_calls_search_and_detail(monkeypatch):
    search_payload = {"query": {"search": [{"title": "File:Example.jpg"}]}}
    detail_payload = {"query": {"pages": {"1": {"title": "File:Example.jpg", "imageinfo": [{
        "url": "https://upload.wikimedia.org/example.jpg",
        "descriptionurl": "https://commons.wikimedia.org/wiki/File:Example.jpg",
        "extmetadata": {
            "LicenseShortName": {"value": "CC0"},
            "Artist": {"value": "Bob"},
            "Attribution": {"value": "Bob"},
            "LicenseUrl": {"value": "https://creativecommons.org/publicdomain/zero/1.0/"},
        },
    }]}}}}
    responses = iter([FakeResponse(search_payload), FakeResponse(detail_payload)])
    monkeypatch.setattr("app.services.media_discovery.httpx.get", lambda *a, **k: next(responses))
    from app.services.media_discovery import WikimediaCommonsAdapter
    results = WikimediaCommonsAdapter().search("example")
    assert len(results) == 1
    assert results[0].license == "CC0"
    assert results[0].rights_status == "ALLOWED"
