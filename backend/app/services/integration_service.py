"""Security Source Integration Service (FR-22).

Orchestrates configured source lifecycles, connection testing, adapter invocation,
and provenance tracking without storing plaintext credentials.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
import uuid
from typing import Any
from sqlalchemy.orm import Session

from backend.app.models import IntegrationSourceRecord, Dataset
from backend.app.adapters.registry import (
    create_adapter,
    get_supported_source_types,
    is_source_type_supported,
)
from backend.app.adapters.base import SourceStatus, SourceType, mask_secret_dict

logger = logging.getLogger(__name__)


def _serialize_source(rec: IntegrationSourceRecord) -> dict[str, Any]:
    """Serialize integration source record ensuring credentials are masked."""
    config_dict = {}
    if rec.config_metadata:
        try:
            config_dict = json.loads(rec.config_metadata)
        except Exception:
            config_dict = {}

    # ALWAYS mask secrets before returning via API
    masked_config = mask_secret_dict(config_dict)

    return {
        "id": rec.id,
        "source_id": rec.source_id,
        "name": rec.name,
        "source_type": rec.source_type,
        "enabled": rec.enabled,
        "connection_status": rec.connection_status,
        "ingestion_frequency": rec.ingestion_frequency,
        "last_ingested_at": rec.last_ingested_at.isoformat() if rec.last_ingested_at else None,
        "last_success_at": rec.last_success_at.isoformat() if rec.last_success_at else None,
        "last_error": rec.last_error,
        "config_metadata": masked_config,
        "created_at": rec.created_at.isoformat() if rec.created_at else None,
        "updated_at": rec.updated_at.isoformat() if rec.updated_at else None,
    }


def get_supported_types() -> list[dict[str, Any]]:
    """Return catalog of supported security data source types (FR-22)."""
    return get_supported_source_types()


def create_source(db: Session, data: dict[str, Any]) -> dict[str, Any]:
    """Register a new external security source integration."""
    name = str(data["name"]).strip()
    source_type = str(data["source_type"]).strip().lower()

    if not is_source_type_supported(source_type):
        raise ValueError(f"Invalid source_type '{source_type}'.")

    source_id = data.get("source_id") or f"SRC-{source_type.upper()}-{uuid.uuid4().hex[:6].upper()}"

    existing = db.query(IntegrationSourceRecord).filter(
        IntegrationSourceRecord.source_id == source_id
    ).first()
    if existing:
        raise ValueError(f"Integration source '{source_id}' already exists.")

    cfg = data.get("config_metadata")
    cfg_str = json.dumps(cfg) if isinstance(cfg, dict) else (cfg or "{}")

    rec = IntegrationSourceRecord(
        source_id=source_id,
        name=name,
        source_type=source_type,
        enabled=data.get("enabled", True),
        connection_status=SourceStatus.DISCONNECTED.value,
        ingestion_frequency=data.get("ingestion_frequency", "daily"),
        config_metadata=cfg_str,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return _serialize_source(rec)


def get_source(db: Session, source_id: str) -> dict[str, Any]:
    """Retrieve integration source by source_id or primary key."""
    rec = None
    if source_id.isdigit():
        rec = db.query(IntegrationSourceRecord).filter(IntegrationSourceRecord.id == int(source_id)).first()
    if not rec:
        rec = db.query(IntegrationSourceRecord).filter(IntegrationSourceRecord.source_id == source_id).first()

    if not rec:
        raise LookupError(f"Integration source '{source_id}' not found.")
    return _serialize_source(rec)


def list_sources(
    db: Session,
    enabled: bool | None = None,
    source_type: str | None = None,
) -> list[dict[str, Any]]:
    """List integration sources with optional status and type filters."""
    query = db.query(IntegrationSourceRecord)
    if enabled is not None:
        query = query.filter(IntegrationSourceRecord.enabled.is_(enabled))
    if source_type:
        query = query.filter(IntegrationSourceRecord.source_type == source_type.lower())

    records = query.order_by(IntegrationSourceRecord.created_at.desc()).all()
    return [_serialize_source(r) for r in records]


def update_source(db: Session, source_id: str, data: dict[str, Any]) -> dict[str, Any]:
    """Update configuration, frequency, or enabled status of an integration source."""
    rec = None
    if source_id.isdigit():
        rec = db.query(IntegrationSourceRecord).filter(IntegrationSourceRecord.id == int(source_id)).first()
    if not rec:
        rec = db.query(IntegrationSourceRecord).filter(IntegrationSourceRecord.source_id == source_id).first()

    if not rec:
        raise LookupError(f"Integration source '{source_id}' not found.")

    if "name" in data and data["name"]:
        rec.name = str(data["name"])
    if "enabled" in data:
        rec.enabled = bool(data["enabled"])
        if not rec.enabled:
            rec.connection_status = SourceStatus.DISABLED.value
    if "ingestion_frequency" in data and data["ingestion_frequency"]:
        rec.ingestion_frequency = str(data["ingestion_frequency"])
    if "config_metadata" in data:
        cfg = data["config_metadata"]
        rec.config_metadata = json.dumps(cfg) if isinstance(cfg, dict) else (cfg or "{}")

    rec.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(rec)
    return _serialize_source(rec)


def delete_source(db: Session, source_id: str) -> bool:
    """Delete an integration source."""
    rec = None
    if source_id.isdigit():
        rec = db.query(IntegrationSourceRecord).filter(IntegrationSourceRecord.id == int(source_id)).first()
    if not rec:
        rec = db.query(IntegrationSourceRecord).filter(IntegrationSourceRecord.source_id == source_id).first()

    if not rec:
        raise LookupError(f"Integration source '{source_id}' not found.")

    db.delete(rec)
    db.commit()
    return True


def test_source_connection(db: Session, source_id: str) -> dict[str, Any]:
    """Execute live adapter connection test.

    MANDATORY RULE: Never claim connected unless test has actually executed successfully.
    """
    rec = None
    if source_id.isdigit():
        rec = db.query(IntegrationSourceRecord).filter(IntegrationSourceRecord.id == int(source_id)).first()
    if not rec:
        rec = db.query(IntegrationSourceRecord).filter(IntegrationSourceRecord.source_id == source_id).first()

    if not rec:
        raise LookupError(f"Integration source '{source_id}' not found.")

    cfg = {}
    if rec.config_metadata:
        try:
            cfg = json.loads(rec.config_metadata)
        except Exception:
            cfg = {}

    adapter = create_adapter(
        source_id=rec.source_id,
        source_type=rec.source_type,
        name=rec.name,
        config=cfg,
    )

    test_result = adapter.test_connection()
    now = datetime.now(timezone.utc)

    if test_result.get("success"):
        rec.connection_status = SourceStatus.CONNECTED.value
        rec.last_error = None
    else:
        rec.connection_status = SourceStatus.ERROR.value
        rec.last_error = test_result.get("message", "Connection test failed.")

    rec.updated_at = now
    db.commit()

    return {
        "source_id": rec.source_id,
        "name": rec.name,
        "source_type": rec.source_type,
        "connection_status": rec.connection_status,
        "status": rec.connection_status,
        "connected": (rec.connection_status == SourceStatus.CONNECTED.value),
        "valid": (rec.connection_status == SourceStatus.CONNECTED.value),
        "test_result": test_result,
        "tested_at": now.isoformat(),
    }


def get_source_health(db: Session, source_id: str) -> dict[str, Any]:
    """Retrieve adapter health, connection status, latency, and error state."""
    rec = None
    if source_id.isdigit():
        rec = db.query(IntegrationSourceRecord).filter(IntegrationSourceRecord.id == int(source_id)).first()
    if not rec:
        rec = db.query(IntegrationSourceRecord).filter(IntegrationSourceRecord.source_id == source_id).first()

    if not rec:
        raise LookupError(f"Integration source '{source_id}' not found.")

    # Execute health check via adapter test_connection
    cfg = {}
    if rec.config_metadata:
        try:
            cfg = json.loads(rec.config_metadata)
        except Exception:
            cfg = {}

    try:
        adapter = create_adapter(
            source_id=rec.source_id,
            source_type=rec.source_type,
            name=rec.name,
            config=cfg,
        )
        health_result = adapter.test_connection()
    except Exception as e:
        health_result = {
            "success": False,
            "latency_ms": 0.0,
            "message": f"Adapter initialization failed: {str(e)}",
            "details": {"error": str(e), "is_mock": False},
        }

    return {
        "source_id": rec.source_id,
        "name": rec.name,
        "source_type": rec.source_type,
        "enabled": rec.enabled,
        "connection_status": rec.connection_status,
        "status": rec.connection_status,
        "healthy": bool(health_result.get("success")),
        "latency_ms": health_result.get("latency_ms", 0.0),
        "last_success_at": rec.last_success_at.isoformat() if rec.last_success_at else None,
        "last_ingested_at": rec.last_ingested_at.isoformat() if rec.last_ingested_at else None,
        "last_error": rec.last_error,
        "is_mock": getattr(adapter, "is_mock", False),
        "details": health_result.get("details", {}),
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }


def ingest_from_source(db: Session, source_id: str) -> dict[str, Any]:
    """Execute on-demand ingestion pull from an external security source."""
    rec = None
    if source_id.isdigit():
        rec = db.query(IntegrationSourceRecord).filter(IntegrationSourceRecord.id == int(source_id)).first()
    if not rec:
        rec = db.query(IntegrationSourceRecord).filter(IntegrationSourceRecord.source_id == source_id).first()

    if not rec:
        raise LookupError(f"Integration source '{source_id}' not found.")

    if not rec.enabled:
        raise ValueError(f"Cannot ingest from disabled source '{rec.source_id}'.")

    cfg = {}
    if rec.config_metadata:
        try:
            cfg = json.loads(rec.config_metadata)
        except Exception:
            cfg = {}

    adapter = create_adapter(
        source_id=rec.source_id,
        source_type=rec.source_type,
        name=rec.name,
        config=cfg,
    )

    now = datetime.now(timezone.utc)
    rec.last_ingested_at = now

    try:
        raw_data = adapter.fetch_data()
        normalized = adapter.normalize_data(raw_data)
        rec.last_success_at = now
        rec.connection_status = SourceStatus.CONNECTED.value
        rec.last_error = None
        db.commit()

        return {
            "source_id": rec.source_id,
            "status": "success",
            "ingested_at": now.isoformat(),
            "records_fetched": len(raw_data.get("raw_records", [])),
            "records_normalized": len(normalized),
            "normalized_sample": normalized[:3],
        }
    except Exception as e:
        rec.connection_status = SourceStatus.ERROR.value
        rec.last_error = str(e)
        db.commit()
        raise RuntimeError(f"Ingestion failed for source '{rec.source_id}': {str(e)}")


def get_source_history(db: Session, source_id: str) -> dict[str, Any]:
    """Retrieve historical dataset ingestion records and runs for a source."""
    rec = None
    if source_id.isdigit():
        rec = db.query(IntegrationSourceRecord).filter(IntegrationSourceRecord.id == int(source_id)).first()
    if not rec:
        rec = db.query(IntegrationSourceRecord).filter(IntegrationSourceRecord.source_id == source_id).first()

    if not rec:
        raise LookupError(f"Integration source '{source_id}' not found.")

    # Query matching Datasets by source_name or source_id
    datasets = db.query(Dataset).filter(
        (Dataset.source_name == rec.name) | (Dataset.source_name == rec.source_id)
    ).order_by(Dataset.imported_at.desc()).all()

    items = [
        {
            "dataset_id": d.id,
            "dataset_type": d.dataset_type,
            "dataset_version": d.dataset_version,
            "imported_at": d.imported_at.isoformat() if d.imported_at else None,
            "status": d.status,
            "rows_received": d.rows_received,
            "rows_accepted": d.rows_accepted,
            "rows_rejected": d.rows_rejected,
            "sha256": d.sha256,
        }
        for d in datasets
    ]

    return {
        "source_id": rec.source_id,
        "name": rec.name,
        "connection_status": rec.connection_status,
        "last_ingested_at": rec.last_ingested_at.isoformat() if rec.last_ingested_at else None,
        "last_success_at": rec.last_success_at.isoformat() if rec.last_success_at else None,
        "total_ingestion_runs": len(items),
        "history": items,
    }
