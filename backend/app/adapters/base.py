"""SourceAdapter Interface and Enums for Security Source Integrations (FR-22).

Defines the contract for external data source adapters with connection testing,
safe credential retrieval via environment variables, data extraction, and normalization.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from enum import Enum
import os
from typing import Any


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


class SourceAdapter(ABC):
    """Abstract Base Class for all security data source adapters."""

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
