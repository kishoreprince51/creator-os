import uuid
from unittest.mock import patch

from app.connectors.base import ConnectorResult
from app.connectors.github import GitHubConnector


def _fake_gh_search(self, query, **kwargs):
    return ConnectorResult(True, data={"items": [
        {
            "id": 123, "full_name": "octo/hello", "owner": {"login": "octo"},
            "html_url": "https://github.com/octo/hello", "description": "AI video tool",
            "created_at": "2026-12-01T00:00:00Z", "updated_at": "2026-12-10T00:00:00Z",
            "pushed_at": "2026-12-10T00:00:00Z", "language": "Python",
            "stargazers_count": 10, "forks_count": 2, "topics": ["ai", "video"],
            "license": {"spdx_id": "MIT", "key": "mit"},
        }
    ], "total_count": 1})


def _fake_gh_health(self):
    from app.connectors.base import ConnectorStatus
    return ConnectorStatus("github", True, False, "ok", ["search"])


def _fake_hf_search(self, query, **kwargs):
    return ConnectorResult(True, data=[
        {"modelId": "org/model", "pipeline_tag": "text-to-video", "library_name": "diffusers",
         "license": "apache-2.0", "lastModified": "2026-12-05T00:00:00Z"}
    ])


def _fake_hf_health(self):
    from app.connectors.base import ConnectorStatus
    return ConnectorStatus("huggingface", True, False, "ok", ["search"])


def _fake_arxiv_search(self, query, **kwargs):
    return ConnectorResult(True, data=[
        {"id": "2601.00001", "title": "Video Gen Paper", "summary": "A paper",
         "published": "2026-12-01T00:00:00Z", "updated": "2026-12-02T00:00:00Z",
         "authors": ["Alice"], "link": "https://arxiv.org/abs/2601.00001", "pdf": None}
    ])


def _fake_arxiv_health(self):
    from app.connectors.base import ConnectorStatus
    return ConnectorStatus("arxiv", True, False, "ok", ["search"])


def _fake_se_search(self, query, **kwargs):
    return ConnectorResult(True, data=[{"question_id": 1, "title": "How to gen video?", "link": "https://stackoverflow.com/q/1", "owner": {"display_name": "bob"}}])


def _fake_se_health(self):
    from app.connectors.base import ConnectorStatus
    return ConnectorStatus("stackexchange", True, False, "ok", ["search"])


def test_research_run_mocked(boss_client, monkeypatch):
    monkeypatch.setattr("app.connectors.github.GitHubConnector.search", _fake_gh_search)
    monkeypatch.setattr("app.connectors.github.GitHubConnector.health_check", _fake_gh_health)
    monkeypatch.setattr("app.connectors.huggingface.HuggingFaceConnector.search", _fake_hf_search)
    monkeypatch.setattr("app.connectors.huggingface.HuggingFaceConnector.health_check", _fake_hf_health)
    monkeypatch.setattr("app.connectors.arxiv.ArxivConnector.search", _fake_arxiv_search)
    monkeypatch.setattr("app.connectors.arxiv.ArxivConnector.health_check", _fake_arxiv_health)
    monkeypatch.setattr("app.connectors.community.StackExchangeConnector.search", _fake_se_search)
    monkeypatch.setattr("app.connectors.community.StackExchangeConnector.health_check", _fake_se_health)

    r = boss_client.post("/api/v1/research/runs", json={"query": "AI video", "days": 7})
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "COMPLETED"
    run_id = data["run_id"]

    gr = boss_client.get(f"/api/v1/research/runs/{run_id}")
    assert gr.status_code == 200
    gdata = gr.json()
    assert len(gdata["findings"]) >= 1

    # findings endpoint
    fr = boss_client.get("/api/v1/research/findings")
    assert fr.status_code == 200
    assert fr.json()["total"] >= 1

    # reports
    rr = boss_client.get("/api/v1/research/reports")
    assert rr.status_code == 200
    assert len(rr.json()) >= 1


def test_github_search_endpoint(boss_client, monkeypatch):
    monkeypatch.setattr("app.connectors.github.GitHubConnector.search", _fake_gh_search)
    r = boss_client.get("/api/v1/research/github/search?q=video&days=7")
    assert r.status_code == 200
    assert r.json()["items"][0]["full_name"] == "octo/hello"


def test_ssrf_validation(boss_client):
    r = boss_client.get("/api/v1/research/github/repositories/foo%20bar/baz")
    assert r.status_code == 400


def test_sources_list(boss_client):
    r = boss_client.get("/api/v1/research/sources")
    assert r.status_code == 200
    assert len(r.json()) >= 7
