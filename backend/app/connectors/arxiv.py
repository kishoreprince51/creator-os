import urllib.parse
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional

import httpx

from .base import BaseConnector, ConnectorResult, ConnectorStatus

ARXIV_API = "https://export.arxiv.org/api/query"
NS = {"atom": "http://www.w3.org/2005/Atom"}


class ArxivConnector(BaseConnector):
    name = "arxiv"

    def health_check(self) -> ConnectorStatus:
        try:
            r = httpx.get(ARXIV_API, params={"search_query": "all:test", "max_results": 1}, timeout=15, follow_redirects=True)
            if r.status_code == 200:
                return ConnectorStatus(self.name, True, False, "ok", ["paper_search"])
            return ConnectorStatus(self.name, False, False, f"http {r.status_code}", [])
        except Exception as e:
            return ConnectorStatus(self.name, False, False, str(e), [])

    def get_capabilities(self) -> List[str]:
        return ["paper_search"]

    def search(self, query: str, **kwargs) -> ConnectorResult:
        params = {
            "search_query": f"all:{query}",
            "start": 0,
            "max_results": kwargs.get("max_results", 20),
            "sortBy": kwargs.get("sort_by", "submittedDate"),
            "sortOrder": "descending",
        }
        try:
            r = httpx.get(ARXIV_API, params=params, timeout=30, follow_redirects=True)
            if r.status_code != 200:
                return ConnectorResult(False, error=f"http {r.status_code}")
            root = ET.fromstring(r.text)
            entries = []
            for e in root.findall("atom:entry", NS):
                entries.append({
                    "id": (e.findtext("atom:id", default="", namespaces=NS) or "").split("/")[-1],
                    "title": (e.findtext("atom:title", default="", namespaces=NS) or "").strip(),
                    "summary": (e.findtext("atom:summary", default="", namespaces=NS) or "").strip(),
                    "published": e.findtext("atom:published", default="", namespaces=NS),
                    "updated": e.findtext("atom:updated", default="", namespaces=NS),
                    "authors": [a.findtext("atom:name", default="", namespaces=NS) for a in e.findall("atom:author", NS)],
                    "link": next((l.get("href") for l in e.findall("atom:link", NS) if l.get("type") == "text/html"), None),
                    "pdf": next((l.get("href") for l in e.findall("atom:link", NS) if l.get("title") == "pdf"), None),
                })
            return ConnectorResult(True, data=entries)
        except Exception as e:
            return ConnectorResult(False, error=str(e))

    def normalize(self, raw: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "external_id": raw.get("id"),
            "title": raw.get("title"),
            "canonical_url": raw.get("link"),
            "author": ", ".join(raw.get("authors", [])),
            "published_at": raw.get("published"),
            "updated_at": raw.get("updated"),
            "content_summary": raw.get("summary"),
            "evidence_type": "paper",
        }
