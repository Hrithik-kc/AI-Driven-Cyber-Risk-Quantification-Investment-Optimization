"""SourceAdapter Interface and Enums for Security Source Integrations (FR-22).

Defines the contract for external data source adapters with connection testing,
safe credential retrieval via environment variables, data extraction, and normalization.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
import os
import re
from typing import Any

SECRET_KEY_PATTERN = re.compile(
    r"(password|token|secret|credential|api_key|auth_token|private_key)",
    re.IGNORECASE,
)


def mask_secret_dict(config: dict[str, Any] | None) -> dict[str, Any]:
    """Mask sensitive credentials in configuration dictionary before logging or API serialization.

    Preserves env_var references (e.g. 'api_key_env_var': 'WAZUH_API_KEY') but masks actual secrets.
    """
    if not config:
        return {}

    masked: dict[str, Any] = {}
    for k, v in config.items():
        if isinstance(v, dict):
            masked[k] = mask_secret_dict(v)
        elif isinstance(k, str) and SECRET_KEY_PATTERN.search(k) and not k.endswith("_env_var"):
            masked[k] = "***MASKED***"
        elif isinstance(v, str) and len(v) > 20 and ("ey" in v or "sk-" in v):
            masked[k] = "***MASKED***"
        else:
            masked[k] = v
    return masked


class SourceStatus(str, Enum):
    CONNECTED = "connected"
    DISCONNECTED = "disconnected"
    ERROR = "error"
    DISABLED = "disabled"
    TESTING = "testing"


class SourceType(str, Enum):
    SIEM = "siem"
    IAM = "iam"
    EDR = "edr"
    CSPM = "cspm"
    ASSET_INVENTORY = "asset_inventory"
    THREAT_INTEL = "threat_intel"
    CSV = "csv"


@dataclass
class NormalizedSecurityRecord:
    """Standard internal representation of ingested security telemetry."""

    event_id: str
    source_id: str
    source_type: str
    event_type: str
    severity: str  # critical | high | medium | low | info
    title: str
    description: str
    entity_type: str  # asset | vulnerability | identity | cloud_resource
    entity_id: str
    old_value: str | None = None
    new_value: str | None = None
    data_label: str = "simulated"  # observed | imported | user_assumption | synthetic | predicted | simulated
    is_mock: bool = False
    attributes: dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        return {
            "event_id": self.event_id,
            "source_id": self.source_id,
            "source_type": self.source_type,
            "event_type": self.event_type,
            "severity": self.severity,
            "title": self.title,
            "description": self.description,
            "entity_type": self.entity_type,
            "entity_id": self.entity_id,
            "old_value": self.old_value,
            "new_value": self.new_value,
            "data_label": self.data_label,
            "is_mock": self.is_mock,
            "attributes": self.attributes,
            "timestamp": self.timestamp.isoformat() if isinstance(self.timestamp, datetime) else str(self.timestamp),
        }


class SourceAdapter(ABC):
    """Abstract Base Class for all security data source adapters."""

    is_mock: bool = False
    source_type: SourceType = SourceType.SIEM

    def __init__(self, source_id: str, name: str, config: dict[str, Any] | None = None) -> None:
        self.source_id = source_id
        self.name = name
        self.config = config or {}

    def get_credential(self, env_var_key: str, default: str | None = None) -> str | None:
        """Safely fetch sensitive credentials from environment variables.

        Adheres to security rule: NEVER store plaintext credentials in configuration.
        """
        env_var_name = self.config.get(env_var_key)
        if env_var_name and isinstance(env_var_name, str):
            # Check environment variable by the name specified in config
            return os.environ.get(env_var_name, default)
        return default

    def validate_config(self) -> tuple[bool, str | None]:
        """Validate adapter-specific configuration prerequisites."""
        endpoint = self.config.get("endpoint") or self.config.get("base_url")
        if not endpoint:
            return False, "Missing required 'endpoint' or 'base_url' in configuration"
        return True, None

    @abstractmethod
    def test_connection(self) -> dict[str, Any]:
        """Test reachability, authentication, and endpoint health.

        Returns
        -------
        dict[str, Any]
            {"success": bool, "latency_ms": float, "message": str, "details": dict | None}
        """
        pass

    @abstractmethod
    def fetch_data(self) -> dict[str, Any]:
        """Extract raw records from the external security source.

        Returns
        -------
        dict[str, Any]
            {"raw_records": list[dict[str, Any]], "metadata": dict[str, Any]}
        """
        pass

    @abstractmethod
    def normalize_data(self, raw_data: dict[str, Any]) -> list[dict[str, Any]]:
        """Transform raw external records into normalized platform entity records."""
        pass
