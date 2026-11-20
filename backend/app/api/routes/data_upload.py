"""Routes for data_upload and dataset provenance (FR-02, 03, 04).

Keep thin: parse -> call service -> return response.
"""

from __future__ import annotations

from enum import Enum
from typing import Any
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_tenant
from backend.app.database import get_db
from backend.app.models import Dataset
from backend.app.services.ingestion_service import process_csv_upload, reset_platform_data

router = APIRouter(tags=["Data Ingestion & Provenance"])


class DataLabelEnum(str, Enum):
    observed = "observed"
    user_provided = "user_provided"
    synthetic = "synthetic"
    predicted = "predicted"


class DatasetTypeEnum(str, Enum):
    assets = "assets"
    vulnerabilities = "vulnerabilities"
    incident_assumptions = "incident_assumptions"
    business_services = "business_services"
    downtime_assumptions = "downtime_assumptions"
    framework_mappings = "framework_mappings"
    controls = "controls"


class ResetScopeEnum(str, Enum):
    calculations = "calculations"  # Soft reset: wipe risk models, assessments, and scenarios to ₹0. Preserves assets & vulns.
    factory = "factory"            # Hard reset: wipe all operational inventory, datasets, and calculations to 0 rows.


class ResetRequest(BaseModel):
    scope: ResetScopeEnum = ResetScopeEnum.calculations
    preserve_controls: bool = True
    preserve_inventory: bool = True
    reseed_sample_data: bool = False


class DatasetAuditOut(BaseModel):
    id: int
    dataset_type: str
    dataset_version: int
    sha256: str
    source_name: str
    source_type: str
    data_label: str
    imported_at: str
    original_filename: str
    raw_path: str
    rows_received: int
    rows_accepted: int
    rows_rejected: int
    status: str
    validation_summary: dict[str, Any]
    superseded_by: int | None = None

    model_config = {"from_attributes": True}


@router.post("/api/data/upload")
@router.post("/data/upload")
async def upload_csv_dataset(
    file: UploadFile = File(..., description="CSV file to upload"),
    dataset_type: DatasetTypeEnum = Form(..., description="assets | vulnerabilities | incident_assumptions"),
    source_name: str = Form(..., description="Descriptive name of the source (e.g. CrowdStrike EDR)"),
    source_type: str = Form(..., description="Source type category (e.g. asset_inventory, edr, scanner)"),
    data_label: DataLabelEnum = Form(..., description="Strict honesty label: observed, user_provided, synthetic, predicted"),
    allow_partial: bool = Form(False, description="If true, valid rows are imported despite row errors"),
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Upload, validate, deduplicate, and ingest a security/business CSV dataset."""
    content_bytes = await file.read()
    filename = file.filename or "upload.csv"
    content_type = file.content_type

    result = process_csv_upload(
        db=db,
        content_bytes=content_bytes,
        filename=filename,
        content_type=content_type,
        dataset_type=dataset_type.value,
        source_name=source_name,
        source_type=source_type,
        data_label=data_label.value,
        allow_partial=allow_partial,
    )

    # Emit webhook event
    if result.get("status") in ("success", "partial"):
        try:
            from backend.app.services.webhook_service import emit_event
            emit_event(
                db,
                event_type="dataset.ingested",
                payload={
                    "dataset_id": result.get("dataset_id"),
                    "dataset_type": dataset_type.value,
                    "rows_accepted": result.get("rows_accepted"),
                    "status": result.get("status"),
                },
                tenant_id=tenant_id,
            )
        except Exception:
            pass

    return result


@router.post("/api/data/reset")
@router.post("/data/reset")
def reset_all_data(
    payload: ResetRequest = ResetRequest(),
    tenant_id: str = Depends(get_current_tenant),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Wipe operational and calculated datasets to 0 rows, ready for custom upload.

    Preserves all tenants, users, and credentials.
    Optionally re-seeds sample datasets if requested.
    """
    result = reset_platform_data(
        db=db,
        scope=payload.scope.value,
        preserve_controls=payload.preserve_controls,
        preserve_inventory=payload.preserve_inventory,
        reseed_sample_data=payload.reseed_sample_data,
        tenant_id=tenant_id,
    )
    return result


@router.get("/api/data/datasets", response_model=list[DatasetAuditOut])
@router.get("/data/datasets", response_model=list[DatasetAuditOut])
def list_datasets(db: Session = Depends(get_db)) -> list[DatasetAuditOut]:
    """List all imported dataset provenance and audit records."""
    datasets = db.query(Dataset).order_by(Dataset.id.desc()).all()
    return [
        DatasetAuditOut(
            id=d.id,
            dataset_type=d.dataset_type,
            dataset_version=d.dataset_version,
            sha256=d.sha256,
            source_name=d.source_name,
            source_type=d.source_type,
            data_label=d.data_label,
            imported_at=d.imported_at.isoformat(),
            original_filename=d.original_filename,
            raw_path=d.raw_path,
            rows_received=d.rows_received,
            rows_accepted=d.rows_accepted,
            rows_rejected=d.rows_rejected,
            status=d.status,
            validation_summary=d.get_summary(),
            superseded_by=d.superseded_by,
        )
        for d in datasets
    ]


@router.get("/api/data/datasets/{dataset_id}", response_model=DatasetAuditOut)
@router.get("/data/datasets/{dataset_id}", response_model=DatasetAuditOut)
def get_dataset(dataset_id: int, db: Session = Depends(get_db)) -> DatasetAuditOut:
    """Get audit details for a specific imported dataset by ID."""
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not dataset:
        raise HTTPException(status_code=404, detail=f"Dataset #{dataset_id} not found.")

    return DatasetAuditOut(
        id=dataset.id,
        dataset_type=dataset.dataset_type,
        dataset_version=dataset.dataset_version,
        sha256=dataset.sha256,
        source_name=dataset.source_name,
        source_type=dataset.source_type,
        data_label=dataset.data_label,
        imported_at=dataset.imported_at.isoformat(),
        original_filename=dataset.original_filename,
        raw_path=dataset.raw_path,
        rows_received=dataset.rows_received,
        rows_accepted=dataset.rows_accepted,
        rows_rejected=dataset.rows_rejected,
        status=dataset.status,
        validation_summary=dataset.get_summary(),
        superseded_by=dataset.superseded_by,
    )
