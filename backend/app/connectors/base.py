from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class ConnectorStatus:
    name: str
    available: bool
    authenticated: bool
    reason: str = ""
    capabilities: List[str] = field(default_factory=list)


@dataclass
class ConnectorResult:
    success: bool
    data: Any = None
    error: Optional[str] = None
    rate_limit_remaining: Optional[int] = None


class BaseConnector(ABC):
    name: str = "base"

    @abstractmethod
    def health_check(self) -> ConnectorStatus:
        ...

    @abstractmethod
    def get_capabilities(self) -> List[str]:
        ...

    @abstractmethod
    def search(self, query: str, **kwargs) -> ConnectorResult:
        ...

    def fetch_details(self, external_id: str) -> ConnectorResult:
        return ConnectorResult(success=False, error="not supported")

    def normalize(self, raw: Any) -> Dict[str, Any]:
        return raw if isinstance(raw, dict) else {}
