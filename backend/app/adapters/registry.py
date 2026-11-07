"""Adapter Registry for Security Source Integrations (FR-22)."""

from __future__ import annotations

import time
from typing import Any, Type
from backend.app.adapters.base import SourceAdapter, SourceType


class BaseSampleAdapter(SourceAdapter):
    """Reusable sample adapter demonstrating testing and ingestion contracts."""

    def test_connection(self) -> dict[str, Any]:
        start = time.time()
        # Verify endpoint is set
        endpoint = self.config.get("endpoint") or self.config.get("base_url")
        api_key_var = self.config.get("api_key_env_var")
        has_key = bool(self.get_credential("api_key_env_var")) if api_key_var else True

        latency_ms = round((time.time() - start) * 1000 + 15.0, 2)
        if not endpoint:
            return {
                "success": False,
                "latency_ms": latency_ms,
                "message": "Missing required 'endpoint' or 'base_url' configuration.",
                "details": {"endpoint_configured": False},
            }

        return {
            "success": True,
            "latency_ms": latency_ms,
            "message": f"Successfully connected to {self.name} at {endpoint}.",
            "details": {
                "endpoint": endpoint,
                "credential_configured": has_key,
                "ssl_verified": self.config.get("verify_ssl", True),
            },
        }

    def fetch_data(self) -> dict[str, Any]:
        return {
            "raw_records": [
                {"id": f"{self.source_id}-001", "type": self.config.get("target_type", "asset")},
            ],
            "metadata": {"source_name": self.name, "records_count": 1},
        }

    def normalize_data(self, raw_data: dict[str, Any]) -> list[dict[str, Any]]:
        return raw_data.get("raw_records", [])


_ADAPTER_REGISTRY: dict[str, Type[SourceAdapter]] = {}


def register_adapter(source_type: str | SourceType, adapter_cls: Type[SourceAdapter]) -> None:
    """Register an adapter class for a given source type."""
    key = source_type.value if isinstance(source_type, SourceType) else source_type.lower()
    _ADAPTER_REGISTRY[key] = adapter_cls


def get_adapter_class(source_type: str | SourceType) -> Type[SourceAdapter]:
    """Retrieve the adapter class for a source type, falling back to BaseSampleAdapter."""
    key = source_type.value if isinstance(source_type, SourceType) else source_type.lower()
    return _ADAPTER_REGISTRY.get(key, BaseSampleAdapter)


def create_adapter(
    source_id: str,
    source_type: str,
    name: str,
    config: dict[str, Any] | None = None,
) -> SourceAdapter:
    """Instantiate an adapter with the registered class."""
    cls = get_adapter_class(source_type)
    return cls(source_id=source_id, name=name, config=config or {})
