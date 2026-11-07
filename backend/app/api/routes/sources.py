"""Routes for Security Source Integrations (FR-22).

Keep thin: parse -> call service -> return.
"""

from __future__ import annotations

from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query, Path
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.services.integration_service import (
    create_source,
    get_source,
    list_sources,
    update_source,
    delete_source,
    test_source_connection,
    ingest_from_source,
    get_source_history,
    get_supported_types,
    get_source_health,
)

router = APIRouter(prefix="/api/integrations/sources", tags=["integrations"])


class SourceCreateRequest(BaseModel):
    name: str = Field(..., description="Descriptive name of the external security source")
    source_type: str = Field(..., description="Source type (siem, iam, edr, cspm, asset_inventory, threat_intel, csv)")
    enabled: bool = Field(True, description="Whether source synchronization is enabled")
    ingestion_frequency: str = Field("daily", description="Sync frequency: hourly, daily, manual")
    config_metadata: dict[str, Any] | None = Field(
        None, description="Connection metadata (endpoints, env var references). Plaintext secrets are strictly prohibited."
    )
    source_id: str | None = Field(None, description="Optional unique identifier")


class SourceUpdateRequest(BaseModel):
    name: str | None = Field(None, description="Updated name")
    enabled: bool | None = Field(None, description="Enable or disable source")
    ingestion_frequency: str | None = Field(None, description="Updated frequency")
    config_metadata: dict[str, Any] | None = Field(None, description="Updated metadata")


@router.post("")
def create_source_endpoint(
    req: SourceCreateRequest,
    db: Session = Depends(get_db),
):
    """Register and configure a new security source integration."""
    try:
        return create_source(db=db, data=req.model_dump())
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create source: {str(e)}")


@router.get("/types")
def list_supported_source_types_endpoint():
    """Retrieve catalog of supported security data source types (FR-22)."""
    types = get_supported_types()
    return {"supported_types": types, "total": len(types)}


@router.get("")
def list_sources_endpoint(
    enabled: bool | None = Query(None, description="Filter by enabled status"),
    source_type: str | None = Query(None, description="Filter by source type"),
    db: Session = Depends(get_db),
):
    """List configured security source integrations."""
    sources = list_sources(db=db, enabled=enabled, source_type=source_type)
    return {"sources": sources, "total": len(sources)}


@router.get("/{id}")
def get_source_endpoint(
    id: str = Path(..., description="Source ID or primary key"),
    db: Session = Depends(get_db),
):
    """Retrieve integration source configuration without exposing secrets."""
    try:
        return get_source(db=db, source_id=id)
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))


@router.put("/{id}")
def update_source_endpoint(
    req: SourceUpdateRequest,
    id: str = Path(..., description="Source ID or primary key"),
    db: Session = Depends(get_db),
):
    """Update security source integration configuration."""
    try:
        return update_source(db=db, source_id=id, data=req.model_dump(exclude_unset=True))
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))


@router.delete("/{id}")
def delete_source_endpoint(
    id: str = Path(..., description="Source ID or primary key"),
    db: Session = Depends(get_db),
):
    """Delete an integration source entry."""
    try:
        delete_source(db=db, source_id=id)
        return {"status": "deleted", "source_id": id}
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))


@router.post("/{id}/test")
def test_connection_endpoint(
    id: str = Path(..., description="Source ID or primary key"),
    db: Session = Depends(get_db),
):
    """Test connectivity and authentication for an integration source."""
    try:
        return test_source_connection(db=db, source_id=id)
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to test connection: {str(e)}")


@router.post("/{id}/validate")
def validate_connection_endpoint(
    id: str = Path(..., description="Source ID or primary key"),
    db: Session = Depends(get_db),
):
    """Validate source connection (alias for test connection endpoint)."""
    try:
        return test_source_connection(db=db, source_id=id)
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to validate connection: {str(e)}")


@router.get("/{id}/health")
def get_source_health_endpoint(
    id: str = Path(..., description="Source ID or primary key"),
    db: Session = Depends(get_db),
):
    """Retrieve detailed adapter health, latency, and status."""
    try:
        return get_source_health(db=db, source_id=id)
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to check source health: {str(e)}")


@router.post("/{id}/ingest")
def trigger_ingest_endpoint(
    id: str = Path(..., description="Source ID or primary key"),
    db: Session = Depends(get_db),
):
    """Trigger on-demand data extraction and ingestion from source."""
    try:
        return ingest_from_source(db=db, source_id=id)
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Source ingestion failed: {str(e)}")


@router.get("/{id}/history")
def get_source_history_endpoint(
    id: str = Path(..., description="Source ID or primary key"),
    db: Session = Depends(get_db),
):
    """Retrieve historical ingestion synchronization runs and datasets for a source."""
    try:
        return get_source_history(db=db, source_id=id)
    except LookupError as le:
        raise HTTPException(status_code=404, detail=str(le))
