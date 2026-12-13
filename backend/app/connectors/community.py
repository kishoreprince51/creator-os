import os
from typing import Any, Dict, List, Optional

import httpx

from .base import BaseConnector, ConnectorResult, ConnectorStatus


class StackExchangeConnector(BaseConnector):
    name = "stackexchange"

    def __init__(self):
        self.key = os.getenv("STACKEXCHANGE_KEY")

    def health_check(self) -> ConnectorStatus:
        try:
            params = {"order": "desc", "sort": "activity", "site": "stackoverflow", "pagesize": 1}
            if self.key:
                params["key"] = self.key
            r = httpx.get("https://api.stackexchange.com/2.3/questions", params=params, timeout=15)
            if r.status_code == 200:
                return ConnectorStatus(self.name, True, bool(self.key), "ok", ["question_search"])
            return ConnectorStatus(self.name, False, bool(self.key), f"http {r.status_code}", [])
        except Exception as e:
            return ConnectorStatus(self.name, False, bool(self.key), str(e), [])

    def get_capabilities(self) -> List[str]:
        return ["question_search"]

    def search(self, query: str, **kwargs) -> ConnectorResult:
        params = {
            "order": "desc",
            "sort": "relevance",
            "intitle": query,
            "site": kwargs.get("site", "stackoverflow"),
            "pagesize": kwargs.get("pagesize", 20),
        }
        if self.key:
            params["key"] = self.key
        try:
            r = httpx.get("https://api.stackexchange.com/2.3/search", params=params, timeout=20)
            if r.status_code != 200:
                return ConnectorResult(False, error=f"http {r.status_code}")
            data = r.json()
            items = data.get("items", [])
            return ConnectorResult(True, data=items)
        except Exception as e:
            return ConnectorResult(False, error=str(e))

    def normalize(self, raw: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "external_id": str(raw.get("question_id")),
            "title": raw.get("title"),
            "canonical_url": raw.get("link"),
            "author": (raw.get("owner") or {}).get("display_name"),
            "published_at": None,
            "content_summary": raw.get("title"),
            "evidence_type": "community",
        }


class RedditConnector(BaseConnector):
    name = "reddit"

    def __init__(self):
        self.client_id = os.getenv("REDDIT_CLIENT_ID")
        self.client_secret = os.getenv("REDDIT_CLIENT_SECRET")
        self._token = None

    def _auth(self) -> bool:
        if not self.client_id or not self.client_secret:
            return False
        try:
            r = httpx.post("https://www.reddit.com/api/v1/access_token",
                           auth=(self.client_id, self.client_secret),
                           data={"grant_type": "client_credentials"},
                           headers={"User-Agent": "CreatorOS/1.0"}, timeout=15)
            if r.status_code == 200:
                self._token = r.json().get("access_token")
                return bool(self._token)
        except Exception:
            pass
        return False

    def health_check(self) -> ConnectorStatus:
        if not self.client_id:
            return ConnectorStatus(self.name, False, False, "missing credentials (REDDIT_CLIENT_ID)", [])
        ok = self._auth()
        return ConnectorStatus(self.name, ok, ok, "ok" if ok else "auth failed", ["search"] if ok else [])

    def get_capabilities(self) -> List[str]:
        return ["search"] if (self.client_id and self.client_secret) else []

    def search(self, query: str, **kwargs) -> ConnectorResult:
        if not self._token and not self._auth():
            return ConnectorResult(False, error="not authenticated")
        headers = {"Authorization": f"Bearer {self._token}", "User-Agent": "CreatorOS/1.0"}
        params = {"q": query, "limit": kwargs.get("limit", 20), "sort": "new", "t": "month"}
        try:
            r = httpx.get("https://oauth.reddit.com/search", headers=headers, params=params, timeout=20)
            if r.status_code != 200:
                return ConnectorResult(False, error=f"http {r.status_code}")
            data = r.json().get("data", {}).get("children", [])
            items = [c.get("data", {}) for c in data]
            return ConnectorResult(True, data=items)
        except Exception as e:
            return ConnectorResult(False, error=str(e))

    def normalize(self, raw: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "external_id": raw.get("id"),
            "title": raw.get("title"),
            "canonical_url": f"https://reddit.com{raw.get('permalink', '')}",
            "author": raw.get("author"),
            "published_at": None,
            "content_summary": raw.get("selftext", "")[:500],
            "evidence_type": "community",
        }


class XConnector(BaseConnector):
    name = "x"

    def __init__(self):
        self.token = os.getenv("X_BEARER_TOKEN")

    def health_check(self) -> ConnectorStatus:
        if not self.token:
            return ConnectorStatus(self.name, False, False, "missing X_BEARER_TOKEN", [])
        return ConnectorStatus(self.name, True, True, "configured (not tested)", ["search"])

    def get_capabilities(self) -> List[str]:
        return ["search"] if self.token else []

    def search(self, query: str, **kwargs) -> ConnectorResult:
        if not self.token:
            return ConnectorResult(False, error="missing credentials")
        headers = {"Authorization": f"Bearer {self.token}"}
        params = {"query": query, "max_results": kwargs.get("limit", 20)}
        try:
            r = httpx.get("https://api.twitter.com/2/tweets/search/recent", headers=headers, params=params, timeout=20)
            if r.status_code != 200:
                return ConnectorResult(False, error=f"http {r.status_code}: {r.text[:200]}")
            return ConnectorResult(True, data=r.json().get("data", []))
        except Exception as e:
            return ConnectorResult(False, error=str(e))

    def normalize(self, raw: Dict[str, Any]) -> Dict[str, Any]:
        return {"external_id": raw.get("id"), "title": raw.get("text", "")[:120], "canonical_url": None, "content_summary": raw.get("text"), "evidence_type": "community"}


class DiscordConnector(BaseConnector):
    name = "discord"

    def __init__(self):
        self.token = os.getenv("DISCORD_BOT_TOKEN")

    def health_check(self) -> ConnectorStatus:
        if not self.token:
            return ConnectorStatus(self.name, False, False, "missing DISCORD_BOT_TOKEN", [])
        return ConnectorStatus(self.name, True, True, "configured (not tested)", [])

    def get_capabilities(self) -> List[str]:
        return []

    def search(self, query: str, **kwargs) -> ConnectorResult:
        return ConnectorResult(False, error="discord search not implemented; bot access required")
