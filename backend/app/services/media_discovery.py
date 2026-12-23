"""License-aware media discovery.

This module adds adapters for openly licensed media search. It records license
metadata and blocks assets that do not meet commercial or modification rules.
"""

from __future__ import annotations

import datetime
from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional
from urllib.parse import quote

import httpx


NC_TOKENS = ("nc", "noncommercial", "non-commercial")
ND_TOKENS = ("nd", "noderivatives", "no-derivatives", "no derivatives")


@dataclass
class DiscoveredMedia:
    provider: str
    media_type: str
    title: str
    source_url: str
    original_url: str
    creator: Optional[str]
    license: str
    license_version: Optional[str]
    license_url: Optional[str]
    attribution: Optional[str]
    commercial_use: str
    modification_allowed: bool
    retrieved_at: str
    rights_status: str


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _license_status(license_slug: str, commercial_required: bool, modification_required: bool) -> str:
    slug = (license_slug or "").lower().replace(" ", "")
    if not slug:
        return "REQUIRES_REVIEW"
    if any(t in slug for t in NC_TOKENS) and commercial_required:
        return "BLOCKED"
    if any(t in slug for t in ND_TOKENS) and modification_required:
        return "BLOCKED"
    if slug in {"cc0", "pdm", "publicdomain"}:
        return "ALLOWED"
    if slug.startswith("cc-") or slug.startswith("cc"):
        return "ALLOWED_WITH_ATTRIBUTION"
    return "REQUIRES_REVIEW"


class OpenverseAdapter:
    name = "openverse"
    base_url = "https://api.openverse.org/v1"

    def search(self, media_type: str, query: str, page_size: int = 10,
               commercial: bool = True, modification: bool = True) -> List[DiscoveredMedia]:
        if media_type not in ("image", "audio"):
            raise ValueError("Openverse supports image and audio")
        url = f"{self.base_url}/{media_type}s/"
        params = {"q": query, "page_size": min(max(page_size, 1), 20)}
        if commercial:
            params["license_type"] = "commercial"
        r = httpx.get(url, params=params, timeout=20)
        r.raise_for_status()
        data = r.json()
        out = []
        for item in data.get("results", []):
            lic = item.get("license") or ""
            out.append(DiscoveredMedia(
                provider=self.name,
                media_type=media_type,
                title=item.get("title") or item.get("id") or "untitled",
                source_url=item.get("foreign_landing_url") or item.get("url") or "",
                original_url=item.get("url") or "",
                creator=item.get("creator"),
                license=lic,
                license_version=item.get("license_version"),
                license_url=item.get("license_url"),
                attribution=item.get("attribution"),
                commercial_use="ALLOWED" if commercial else "UNKNOWN",
                modification_allowed=modification,
                retrieved_at=_now(),
                rights_status=_license_status(lic, commercial, modification),
            ))
        return out


class WikimediaCommonsAdapter:
    name = "wikimedia_commons"
    api_url = "https://commons.wikimedia.org/w/api.php"

    def search(self, query: str, limit: int = 10, commercial: bool = True,
               modification: bool = True) -> List[DiscoveredMedia]:
        search_params = {
            "action": "query",
            "list": "search",
            "srsearch": query,
            "srnamespace": "6",
            "srlimit": min(max(limit, 1), 20),
            "format": "json",
        }
        r = httpx.get(self.api_url, params=search_params, timeout=20)
        r.raise_for_status()
        search_data = r.json()
        titles = [x.get("title") for x in search_data.get("query", {}).get("search", []) if x.get("title")]
        if not titles:
            return []
        detail_params = {
            "action": "query",
            "titles": "|".join(titles),
            "prop": "imageinfo",
            "iiprop": "url|extmetadata",
            "iiurlwidth": "640",
            "format": "json",
        }
        r2 = httpx.get(self.api_url, params=detail_params, timeout=20)
        r2.raise_for_status()
        pages = r2.json().get("query", {}).get("pages", {})
        out = []
        for page in pages.values():
            info_list = page.get("imageinfo") or []
            if not info_list:
                continue
            info = info_list[0]
            meta = info.get("extmetadata") or {}
            lic = (meta.get("LicenseShortName", {}) or {}).get("value") or (meta.get("License", {}) or {}).get("value") or ""
            creator = (meta.get("Artist", {}) or {}).get("value")
            attribution = (meta.get("Attribution", {}) or {}).get("value")
            license_url = (meta.get("LicenseUrl", {}) or {}).get("value")
            original_url = info.get("url") or info.get("descriptionurl") or ""
            out.append(DiscoveredMedia(
                provider=self.name,
                media_type="image",
                title=page.get("title", "").replace("File:", ""),
                source_url=info.get("descriptionurl") or original_url,
                original_url=original_url,
                creator=creator,
                license=lic,
                license_version=(meta.get("LicenseVersion", {}) or {}).get("value"),
                license_url=license_url,
                attribution=attribution,
                commercial_use="ALLOWED" if commercial else "UNKNOWN",
                modification_allowed=modification,
                retrieved_at=_now(),
                rights_status=_license_status(lic, commercial, modification),
            ))
        return out


def search_media(provider: str, media_type: str, query: str, **kwargs) -> List[Dict[str, Any]]:
    if provider == "openverse":
        adapter = OpenverseAdapter()
        results = adapter.search(media_type, query, **kwargs)
    elif provider == "wikimedia_commons":
        adapter = WikimediaCommonsAdapter()
        results = adapter.search(query, **kwargs)
    else:
        raise ValueError(f"Unknown provider: {provider}")
    return [asdict(r) for r in results]
