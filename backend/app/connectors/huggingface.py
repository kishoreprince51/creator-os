import os
from typing import Any, Dict, List, Optional

import httpx

from .base import BaseConnector, ConnectorResult, ConnectorStatus

HF_API = "https://huggingface.co/api"


class HuggingFaceConnector(BaseConnector):
    name = "huggingface"

    def __init__(self, token: Optional[str] = None):
        self.token = token or os.getenv("HUGGINGFACE_TOKEN")
        self._headers = {}
        if self.token:
            self._headers["Authorization"] = f"Bearer {self.token}"

    def health_check(self) -> ConnectorStatus:
        try:
            r = httpx.get(f"{HF_API}/models", params={"limit": 1}, headers=self._headers, timeout=10)
            if r.status_code == 200:
                return ConnectorStatus(self.name, True, bool(self.token), "ok", ["model_search", "model_info"])
            return ConnectorStatus(self.name, False, bool(self.token), f"http {r.status_code}", [])
        except Exception as e:
            return ConnectorStatus(self.name, False, bool(self.token), str(e), [])

    def get_capabilities(self) -> List[str]:
        return ["model_search", "model_info", "model_card"]

    def search(self, query: str, **kwargs) -> ConnectorResult:
        params = {"search": query, "limit": kwargs.get("limit", 30)}
        if kwargs.get("pipeline_tag"):
            params["pipeline_tag"] = kwargs["pipeline_tag"]
        try:
            r = httpx.get(f"{HF_API}/models", params=params, headers=self._headers, timeout=20)
            if r.status_code != 200:
                return ConnectorResult(False, error=f"http {r.status_code}")
            return ConnectorResult(True, data=r.json())
        except Exception as e:
            return ConnectorResult(False, error=str(e))

    def fetch_details(self, model_id: str) -> ConnectorResult:
        try:
            r = httpx.get(f"{HF_API}/models/{model_id}", headers=self._headers, timeout=20)
            if r.status_code != 200:
                return ConnectorResult(False, error=f"http {r.status_code}")
            return ConnectorResult(True, data=r.json())
        except Exception as e:
            return ConnectorResult(False, error=str(e))

    def normalize(self, raw: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "model_id": raw.get("modelId") or raw.get("id"),
            "model_url": f"https://huggingface.co/{raw.get('modelId') or raw.get('id')}",
            "owner": (raw.get("modelId") or raw.get("id", "")).split("/")[0],
            "description": raw.get("pipeline_tag"),
            "pipeline_tag": raw.get("pipeline_tag"),
            "library_name": raw.get("library_name"),
            "license_metadata": {"license": raw.get("license")},
            "last_modified": raw.get("lastModified"),
            "downloads": raw.get("downloads"),
            "likes": raw.get("likes"),
        }
