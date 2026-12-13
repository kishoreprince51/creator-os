import os
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import httpx

from .base import BaseConnector, ConnectorResult, ConnectorStatus


GITHUB_API = "https://api.github.com"


def _parse_date(s: Optional[str]) -> Optional[datetime]:
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except Exception:
        return None


class GitHubConnector(BaseConnector):
    name = "github"

    def __init__(self, token: Optional[str] = None):
        self.token = token or os.getenv("GITHUB_TOKEN")
        self._headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        if self.token:
            self._headers["Authorization"] = f"Bearer {self.token}"

    def health_check(self) -> ConnectorStatus:
        try:
            r = httpx.get(f"{GITHUB_API}/rate_limit", headers=self._headers, timeout=10)
            if r.status_code == 200:
                return ConnectorStatus(self.name, True, bool(self.token), "ok", ["search", "repo_details", "releases"])
            return ConnectorStatus(self.name, False, bool(self.token), f"http {r.status_code}", [])
        except Exception as e:
            return ConnectorStatus(self.name, False, bool(self.token), str(e), [])

    def get_capabilities(self) -> List[str]:
        return ["search_repositories", "repository_details", "releases", "commits"]

    def search(self, query: str, **kwargs) -> ConnectorResult:
        # kwargs: created_from, updated_from, sort, order, per_page, page
        params = {"q": query, "per_page": kwargs.get("per_page", 30), "page": kwargs.get("page", 1)}
        if kwargs.get("sort"):
            params["sort"] = kwargs["sort"]
            params["order"] = kwargs.get("order", "desc")
        try:
            r = httpx.get(f"{GITHUB_API}/search/repositories", headers=self._headers, params=params, timeout=20)
            if r.status_code == 403:
                return ConnectorResult(False, error="rate limited or forbidden", rate_limit_remaining=0)
            if r.status_code != 200:
                return ConnectorResult(False, error=f"http {r.status_code}: {r.text[:200]}")
            data = r.json()
            items = data.get("items", [])
            remaining = r.headers.get("X-RateLimit-Remaining")
            return ConnectorResult(True, data={"items": items, "total_count": data.get("total_count", 0)}, rate_limit_remaining=int(remaining) if remaining else None)
        except Exception as e:
            return ConnectorResult(False, error=str(e))

    def fetch_details(self, full_name: str) -> ConnectorResult:
        try:
            r = httpx.get(f"{GITHUB_API}/repos/{full_name}", headers=self._headers, timeout=20)
            if r.status_code != 200:
                return ConnectorResult(False, error=f"http {r.status_code}")
            repo = r.json()
            # README
            readme = None
            try:
                rr = httpx.get(f"{GITHUB_API}/repos/{full_name}/readme", headers=self._headers, timeout=20)
                if rr.status_code == 200:
                    readme = rr.json().get("content")
            except Exception:
                pass
            # license
            lic = repo.get("license") or {}
            return ConnectorResult(True, data={"repo": repo, "readme_b64": readme, "license": lic})
        except Exception as e:
            return ConnectorResult(False, error=str(e))

    def get_releases(self, full_name: str, per_page: int = 10) -> ConnectorResult:
        try:
            r = httpx.get(f"{GITHUB_API}/repos/{full_name}/releases", headers=self._headers, params={"per_page": per_page}, timeout=20)
            if r.status_code != 200:
                return ConnectorResult(False, error=f"http {r.status_code}")
            return ConnectorResult(True, data=r.json())
        except Exception as e:
            return ConnectorResult(False, error=str(e))

    def normalize(self, raw: Dict[str, Any]) -> Dict[str, Any]:
        lic = raw.get("license") or {}
        return {
            "external_id": str(raw.get("id")),
            "full_name": raw.get("full_name"),
            "owner": (raw.get("owner") or {}).get("login"),
            "url": raw.get("html_url"),
            "description": raw.get("description"),
            "created_at_source": raw.get("created_at"),
            "updated_at_source": raw.get("updated_at"),
            "pushed_at_source": raw.get("pushed_at"),
            "license_metadata": lic,
            "primary_language": raw.get("language"),
            "stars": raw.get("stargazers_count", 0),
            "forks": raw.get("forks_count", 0),
            "topics": raw.get("topics", []),
        }
