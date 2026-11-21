"""Ingestion Service — Orchestration layer for CSV uploads and provenance (FR-02, 03, 04).

Coordinates file validation, pandas parsing, schema validation, deduplication,
raw file preservation, and database persistence.
"""

from __future__ import annotations

import io
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy.orm import Session

from backend.app.models import (
    Dataset,
    AssetRecord,
    VulnerabilityRecord,
    IncidentAssumptionRecord,
    BusinessServiceRecord,
    DowntimeAssumptionRecord,
    FrameworkMappingRecord,
    Control,
)
from backend.app.ingestion.schemas.base import ValidationIssue
from backend.app.ingestion.schemas.assets import AssetSchema
from backend.app.ingestion.schemas.vulnerabilities import VulnerabilitySchema
from backend.app.ingestion.schemas.incident_assumptions import IncidentAssumptionSchema
from backend.app.ingestion.schemas.business_services import BusinessServiceSchema
from backend.app.ingestion.schemas.downtime_assumptions import DowntimeAssumptionSchema
from backend.app.ingestion.schemas.framework_mappings import FrameworkMappingSchema
from backend.app.ingestion.schemas.controls import ControlSchema
from backend.app.ingestion.validators import (
    validate_file_metadata,
    validate_file_bytes,
    check_duplicate_headers,
    detect_secrets_in_headers,
    detect_secrets_in_records,
    check_forbidden_unit_columns,
)
from backend.app.ingestion.dedup import (
    compute_file_sha256,
    check_in_file_duplicate_keys,
    sanitize_upload_filename,
)

RAW_UPLOADS_DIR = Path(__file__).resolve().parent.parent.parent.parent / "data" / "raw_uploads"

SCHEMAS: dict[str, Any] = {
    "assets": AssetSchema(),
    "vulnerabilities": VulnerabilitySchema(),
    "incident_assumptions": IncidentAssumptionSchema(),
    "business_services": BusinessServiceSchema(),
    "downtime_assumptions": DowntimeAssumptionSchema(),
    "framework_mappings": FrameworkMappingSchema(),
    "controls": ControlSchema(),
}

KEY_FIELDS: dict[str, list[str]] = {
    "assets": ["asset_id"],
    "vulnerabilities": ["cve_id", "asset_id"],
    "incident_assumptions": ["scenario_id"],
    "business_services": ["service_id"],
    "downtime_assumptions": ["scenario_id"],
    "framework_mappings": ["mapping_id"],
    "controls": ["control_id"],
}


def process_csv_upload(
    db: Session,
    content_bytes: bytes,
    filename: str,
    content_type: str | None,
    dataset_type: str,
    source_name: str,
    source_type: str,
    data_label: str,
    allow_partial: bool = False,
    retrieved_at: datetime | None = None,
) -> dict[str, Any]:
    """Process, validate, audit, and ingest an uploaded CSV file."""
    # Ensure raw uploads directory exists
    RAW_UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

    errors: list[ValidationIssue] = []
    warnings: list[ValidationIssue] = []

    # 1. Validate dataset_type
    if dataset_type not in SCHEMAS:
        errors.append(
            ValidationIssue(
                row_number=1,
                column="dataset_type",
                value=dataset_type,
                code="INVALID_DATASET_TYPE",
                severity="error",
                message=f"dataset_type '{dataset_type}' is unsupported. Allowed: {', '.join(SCHEMAS.keys())}.",
            )
        )
        return _build_response(
            status="rejected",
            dataset_id=None,
            dataset_type=dataset_type,
            rows_received=0,
            rows_accepted=0,
            rows_rejected=0,
            warnings=warnings,
            errors=errors,
            source_meta={
                "source_name": source_name,
                "source_type": source_type,
                "imported_at": datetime.now(timezone.utc).isoformat(),
                "dataset_hash": "",
                "dataset_version": 1,
                "data_label": data_label,
            },
        )

    # 2. File metadata validation
    meta_err = validate_file_metadata(filename, content_type)
    if meta_err:
        errors.append(meta_err)
        return _build_response(
            status="rejected",
            dataset_id=None,
            dataset_type=dataset_type,
            rows_received=0,
            rows_accepted=0,
            rows_rejected=0,
            warnings=warnings,
            errors=errors,
            source_meta={
                "source_name": source_name,
                "source_type": source_type,
                "imported_at": datetime.now(timezone.utc).isoformat(),
                "dataset_hash": "",
                "dataset_version": 1,
                "data_label": data_label,
            },
        )

    # 3. Byte validation & UTF-8 decoding
    max_mb = float(os.getenv("MAX_UPLOAD_MB", "10.0"))
    file_bytes_res = validate_file_bytes(content_bytes, max_mb=max_mb)
    if not file_bytes_res.is_valid or not file_bytes_res.decoded_text:
        errors.extend(file_bytes_res.errors)
        return _build_response(
            status="rejected",
            dataset_id=None,
            dataset_type=dataset_type,
            rows_received=0,
            rows_accepted=0,
            rows_rejected=0,
            warnings=warnings,
            errors=errors,
            source_meta={
                "source_name": source_name,
                "source_type": source_type,
                "imported_at": datetime.now(timezone.utc).isoformat(),
                "dataset_hash": "",
                "dataset_version": 1,
                "data_label": data_label,
            },
        )

    # 4. SHA-256 and duplicate dataset check
    file_hash = compute_file_sha256(content_bytes)

    existing_dup = (
        db.query(Dataset)
        .filter(Dataset.dataset_type == dataset_type, Dataset.sha256 == file_hash, Dataset.status.in_(["accepted", "accepted_with_warnings"]))
        .first()
    )
    if existing_dup:
        return _build_response(
            status="duplicate_dataset",
            dataset_id=existing_dup.id,
            dataset_type=dataset_type,
            rows_received=existing_dup.rows_received,
            rows_accepted=0,
            rows_rejected=0,
            warnings=[
                ValidationIssue(
                    row_number=1,
                    column="file",
                    value=file_hash[:12],
                    code="DUPLICATE_DATASET",
                    severity="warning",
                    message=f"Dataset with identical SHA-256 ({file_hash[:12]}) already exists (Dataset #{existing_dup.id}). Nothing imported.",
                )
            ],
            errors=[],
            source_meta={
                "source_name": existing_dup.source_name,
                "source_type": existing_dup.source_type,
                "imported_at": existing_dup.imported_at.isoformat(),
                "dataset_hash": file_hash,
                "dataset_version": existing_dup.dataset_version,
                "data_label": existing_dup.data_label,
            },
        )

    # 5. Determine versioning (check previous imports of same source & type)
    latest_version_ds = (
        db.query(Dataset)
        .filter(Dataset.dataset_type == dataset_type, Dataset.source_name == source_name)
        .order_by(Dataset.dataset_version.desc())
        .first()
    )
    current_version = (latest_version_ds.dataset_version + 1) if latest_version_ds else 1

    # 6. Save raw file securely
    clean_filename = sanitize_upload_filename(filename)
    timestamp_prefix = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    raw_file_name = f"{timestamp_prefix}_{file_hash[:12]}_{clean_filename}"
    raw_file_path = (RAW_UPLOADS_DIR / raw_file_name).resolve()
    if not raw_file_path.is_relative_to(RAW_UPLOADS_DIR.resolve()):
        raise ValueError("Security violation: path traversal attempt detected in upload filename.")
    raw_file_path.write_bytes(content_bytes)


    # 7. Parse CSV using pandas with dtype=str, keep_default_na=False
    try:
        df = pd.read_csv(io.StringIO(file_bytes_res.decoded_text), dtype=str, keep_default_na=False)
    except Exception as exc:
        errors.append(
            ValidationIssue(
                row_number=1,
                column="file",
                value="",
                code="CSV_PARSE_ERROR",
                severity="error",
                message=f"Failed to parse CSV: {exc}",
            )
        )
        return _persist_and_respond(
            db=db,
            status="rejected",
            dataset_type=dataset_type,
            dataset_version=current_version,
            file_hash=file_hash,
            source_name=source_name,
            source_type=source_type,
            data_label=data_label,
            retrieved_at=retrieved_at,
            clean_filename=clean_filename,
            raw_file_path=str(raw_file_path),
            rows_received=0,
            rows_accepted=0,
            rows_rejected=0,
            warnings=warnings,
            errors=errors,
            previous_ds=latest_version_ds,
            accepted_records=[],
        )

    rows_received = len(df)
    headers = list(df.columns)

    # Header-level checks
    dup_header_errs = check_duplicate_headers(headers)
    errors.extend(dup_header_errs)

    sec_header_errs = detect_secrets_in_headers(headers)
    errors.extend(sec_header_errs)

    unit_errs = check_forbidden_unit_columns(headers)
    errors.extend(unit_errs)

    schema = SCHEMAS[dataset_type]
    missing_required = [col for col in schema.required_columns if col not in headers]
    for col in missing_required:
        errors.append(
            ValidationIssue(
                row_number=1,
                column=col,
                value="",
                code="MISSING_REQUIRED_COLUMN",
                severity="error",
                message=f"Required column '{col}' is missing from CSV header.",
            )
        )

    # Unknown extra columns are warnings, not errors
    known_columns = set(schema.required_columns) | set(schema.optional_columns)
    for col in headers:
        if col not in known_columns and not any(e.column == col for e in (sec_header_errs + unit_errs)):
            warnings.append(
                ValidationIssue(
                    row_number=1,
                    column=col,
                    value=col,
                    code="UNKNOWN_COLUMN",
                    severity="warning",
                    message=f"Unrecognized column '{col}' will be ignored.",
                )
            )

    # If header validation failed, stop here
    if errors:
        return _persist_and_respond(
            db=db,
            status="rejected",
            dataset_type=dataset_type,
            dataset_version=current_version,
            file_hash=file_hash,
            source_name=source_name,
            source_type=source_type,
            data_label=data_label,
            retrieved_at=retrieved_at,
            clean_filename=clean_filename,
            raw_file_path=str(raw_file_path),
            rows_received=rows_received,
            rows_accepted=0,
            rows_rejected=rows_received,
            warnings=warnings,
            errors=errors,
            previous_ds=latest_version_ds,
            accepted_records=[],
        )

    # Convert records to dicts for row-level validation
    records: list[dict[str, str]] = df.to_dict(orient="records")

    # Detect secrets in cell contents
    secret_cell_errs = detect_secrets_in_records(records)
    if secret_cell_errs:
        errors.extend(secret_cell_errs)
        return _persist_and_respond(
            db=db,
            status="rejected",
            dataset_type=dataset_type,
            dataset_version=current_version,
            file_hash=file_hash,
            source_name=source_name,
            source_type=source_type,
            data_label=data_label,
            retrieved_at=retrieved_at,
            clean_filename=clean_filename,
            raw_file_path=str(raw_file_path),
            rows_received=rows_received,
            rows_accepted=0,
            rows_rejected=rows_received,
            warnings=warnings,
            errors=errors,
            previous_ds=latest_version_ds,
            accepted_records=[],
        )

    # In-file duplicate primary key checks
    key_fields = KEY_FIELDS.get(dataset_type, [])
    if key_fields:
        in_file_dups = check_in_file_duplicate_keys(records, key_fields)
        errors.extend(in_file_dups)

    # 8. Row-by-row schema validation
    accepted_rows: list[dict[str, Any]] = []
    row_errors: list[ValidationIssue] = []

    # Pre-fetch existing asset IDs if validating vulnerabilities
    existing_asset_ids: set[str] = set()
    if dataset_type == "vulnerabilities":
        existing_assets = db.query(AssetRecord.asset_id).filter(AssetRecord.is_current == True).all()  # noqa: E712
        existing_asset_ids = {a[0] for a in existing_assets}

    for idx, raw_row in enumerate(records, start=2):
        val_res = schema.validate_row(raw_row, row_number=idx)
        if len(val_res) == 2:
            cleaned_row, r_errs = val_res
            r_warns = []
        else:
            cleaned_row, r_errs, r_warns = val_res
        warnings.extend(r_warns)

        if not cleaned_row:
            row_errors.extend(r_errs)
            continue

        # Cross-reference check for vulnerabilities
        if dataset_type == "vulnerabilities" and cleaned_row.get("asset_id"):
            asset_ref = cleaned_row["asset_id"]
            if asset_ref not in existing_asset_ids:
                r_errs.append(
                    ValidationIssue(
                        row_number=idx,
                        column="asset_id",
                        value=asset_ref,
                        code="UNKNOWN_ASSET_REFERENCE",
                        severity="error",
                        message=f"unknown asset_id '{asset_ref}' (asset does not exist in active assets inventory).",
                    )
                )

        if r_errs:
            row_errors.extend(r_errs)
        else:
            accepted_rows.append(cleaned_row)

    errors.extend(row_errors)

    # 9. Atomic vs allow_partial decision
    if errors and not allow_partial:
        # Atomic rejection: no rows accepted
        return _persist_and_respond(
            db=db,
            status="rejected",
            dataset_type=dataset_type,
            dataset_version=current_version,
            file_hash=file_hash,
            source_name=source_name,
            source_type=source_type,
            data_label=data_label,
            retrieved_at=retrieved_at,
            clean_filename=clean_filename,
            raw_file_path=str(raw_file_path),
            rows_received=rows_received,
            rows_accepted=0,
            rows_rejected=rows_received,
            warnings=warnings,
            errors=errors,
            previous_ds=latest_version_ds,
            accepted_records=[],
        )

    # Allow partial or fully valid
    final_status = "accepted"
    if errors or warnings:
        final_status = "accepted_with_warnings" if accepted_rows else "rejected"

    rows_accepted = len(accepted_rows)
    rows_rejected = rows_received - rows_accepted

    return _persist_and_respond(
        db=db,
        status=final_status,
        dataset_type=dataset_type,
        dataset_version=current_version,
        file_hash=file_hash,
        source_name=source_name,
        source_type=source_type,
        data_label=data_label,
        retrieved_at=retrieved_at,
        clean_filename=clean_filename,
        raw_file_path=str(raw_file_path),
        rows_received=rows_received,
        rows_accepted=rows_accepted,
        rows_rejected=rows_rejected,
        warnings=warnings,
        errors=errors,
        previous_ds=latest_version_ds,
        accepted_records=accepted_rows,
    )


def _persist_and_respond(
    db: Session,
    status: str,
    dataset_type: str,
    dataset_version: int,
    file_hash: str,
    source_name: str,
    source_type: str,
    data_label: str,
    retrieved_at: datetime | None,
    clean_filename: str,
    raw_file_path: str,
    rows_received: int,
    rows_accepted: int,
    rows_rejected: int,
    warnings: list[ValidationIssue],
    errors: list[ValidationIssue],
    previous_ds: Dataset | None,
    accepted_records: list[dict[str, Any]],
) -> dict[str, Any]:
    """Persist Dataset audit record, normalized rows, and handle superseding."""
    now_utc = datetime.now(timezone.utc)

    # Create Dataset provenance record
    dataset_record = Dataset(
        dataset_type=dataset_type,
        dataset_version=dataset_version,
        sha256=file_hash,
        source_name=source_name,
        source_type=source_type,
        data_label=data_label,
        imported_at=now_utc,
        retrieved_at=retrieved_at,
        original_filename=clean_filename,
        raw_path=raw_file_path,
        rows_received=rows_received,
        rows_accepted=rows_accepted,
        rows_rejected=rows_rejected,
        status=status,
    )
    dataset_record.set_summary({
        "warnings_count": len(warnings),
        "errors_count": len(errors),
    })

    db.add(dataset_record)
    db.flush()  # obtain dataset_record.id

    # If accepted or accepted_with_warnings, insert normalized rows & supersede older versions
    if status in ("accepted", "accepted_with_warnings") and accepted_records:
        if previous_ds:
            previous_ds.superseded_by = dataset_record.id
            # Mark previous records as not current
            if dataset_type == "assets":
                db.query(AssetRecord).filter(AssetRecord.dataset_id == previous_ds.id).update({"is_current": False})
            elif dataset_type == "vulnerabilities":
                db.query(VulnerabilityRecord).filter(VulnerabilityRecord.dataset_id == previous_ds.id).update({"is_current": False})
            elif dataset_type == "incident_assumptions":
                db.query(IncidentAssumptionRecord).filter(IncidentAssumptionRecord.dataset_id == previous_ds.id).update({"is_current": False})
            elif dataset_type == "business_services":
                db.query(BusinessServiceRecord).filter(BusinessServiceRecord.dataset_id == previous_ds.id).update({"is_current": False})
            elif dataset_type == "downtime_assumptions":
                db.query(DowntimeAssumptionRecord).filter(DowntimeAssumptionRecord.dataset_id == previous_ds.id).update({"is_current": False})
            elif dataset_type == "framework_mappings":
                db.query(FrameworkMappingRecord).filter(FrameworkMappingRecord.dataset_id == previous_ds.id).update({"is_current": False})

        # Insert accepted records
        if dataset_type == "assets":
            for row in accepted_records:
                db.add(
                    AssetRecord(
                        asset_id=row["asset_id"],
                        asset_type=row["asset_type"],
                        criticality=row["criticality"],
                        asset_value_inr=row["asset_value_inr"],
                        internet_exposed=row["internet_exposed"],
                        owner=row.get("owner"),
                        service_id=row.get("service_id"),
                        source=row.get("source") or source_name,
                        source_date=row["source_date"],
                        data_label=data_label,
                        dataset_id=dataset_record.id,
                        is_current=True,
                    )
                )
        elif dataset_type == "vulnerabilities":
            for row in accepted_records:
                db.add(
                    VulnerabilityRecord(
                        cve_id=row["cve_id"],
                        asset_id=row["asset_id"],
                        cvss_score=row.get("cvss_score"),
                        known_exploited=row["known_exploited"],
                        status=row["status"],
                        source=row.get("source") or source_name,
                        source_date=row["source_date"],
                        data_label=data_label,
                        dataset_id=dataset_record.id,
                        is_current=True,
                    )
                )
        elif dataset_type == "incident_assumptions":
            for row in accepted_records:
                db.add(
                    IncidentAssumptionRecord(
                        scenario_id=row["scenario_id"],
                        event_frequency_per_year=row["event_frequency_per_year"],
                        loss_magnitude_inr=row["loss_magnitude_inr"],
                        source_or_rationale=row["source_or_rationale"],
                        source=row.get("source") or source_name,
                        source_date=row.get("source_date"),
                        data_label=data_label,
                        dataset_id=dataset_record.id,
                        is_current=True,
                    )
                )
        elif dataset_type == "business_services":
            for row in accepted_records:
                db.add(
                    BusinessServiceRecord(
                        service_id=row["service_id"],
                        name=row["name"],
                        criticality=row["criticality"],
                        owner=row.get("owner"),
                        dependencies=row.get("dependencies"),
                        source=row.get("source") or source_name,
                        source_date=row["source_date"],
                        data_label=data_label,
                        dataset_id=dataset_record.id,
                        is_current=True,
                    )
                )
        elif dataset_type == "downtime_assumptions":
            for row in accepted_records:
                db.add(
                    DowntimeAssumptionRecord(
                        scenario_id=row["scenario_id"],
                        service_id=row.get("service_id"),
                        asset_id=row.get("asset_id"),
                        outage_duration_hours=row["outage_duration_hours"],
                        downtime_cost_per_hour_inr=row["downtime_cost_per_hour_inr"],
                        included_cost_categories=row.get("included_cost_categories"),
                        already_in_loss_magnitude=row.get("already_in_loss_magnitude", False),
                        direct_loss_inr=row.get("direct_loss_inr", 0.0),
                        source=row.get("source") or source_name,
                        source_date=row.get("source_date"),
                        data_label=data_label,
                        dataset_id=dataset_record.id,
                        is_current=True,
                    )
                )
        elif dataset_type == "framework_mappings":
            for row in accepted_records:
                db.add(
                    FrameworkMappingRecord(
                        mapping_id=row["mapping_id"],
                        framework_id=row.get("framework_id", "NIST_CSF_2_0"),
                        framework_control_or_outcome=row["framework_control_or_outcome"],
                        function_id=row["function_id"],
                        category_id=row["category_id"],
                        subcategory_id=row.get("subcategory_id"),
                        control_id=row["control_id"],
                        evidence_ref=row.get("evidence_ref"),
                        mapping_rationale=row["mapping_rationale"],
                        review_status=row["review_status"],
                        implementation_status=row["implementation_status"],
                        source=row.get("source") or source_name,
                        source_date=row.get("source_date"),
                        data_label=data_label,
                        dataset_id=dataset_record.id,
                        is_current=True,
                    )
                )
        elif dataset_type == "controls":
            for row in accepted_records:
                existing = db.query(Control).filter(
                    (Control.name == row["control_name"]) | (Control.id == row["control_id"] if str(row["control_id"]).isdigit() else False)
                ).first()
                if existing:
                    existing.cost = row["cost_inr"]
                    existing.effectiveness = row["effectiveness_assumption"]
                else:
                    db.add(
                        Control(
                            name=row["control_name"],
                            cost=row["cost_inr"],
                            effectiveness=row["effectiveness_assumption"],
                        )
                    )

    db.commit()

    return _build_response(
        status=status,
        dataset_id=dataset_record.id,
        dataset_type=dataset_type,
        rows_received=rows_received,
        rows_accepted=rows_accepted,
        rows_rejected=rows_rejected,
        warnings=warnings,
        errors=errors,
        source_meta={
            "source_name": source_name,
            "source_type": source_type,
            "imported_at": now_utc.isoformat(),
            "dataset_hash": file_hash,
            "dataset_version": dataset_version,
            "data_label": data_label,
        },
    )


def _build_response(
    status: str,
    dataset_id: int | None,
    dataset_type: str,
    rows_received: int,
    rows_accepted: int,
    rows_rejected: int,
    warnings: list[ValidationIssue],
    errors: list[ValidationIssue],
    source_meta: dict[str, Any],
) -> dict[str, Any]:
    """Format upload response and cap error/warning lists at 200 items."""
    total_errors_count = len(errors)
    total_warnings_count = len(warnings)

    capped_errors = [e.to_dict() for e in errors[:200]]
    capped_warnings = [w.to_dict() for w in warnings[:200]]

    return {
        "dataset_id": dataset_id,
        "dataset_type": dataset_type,
        "status": status,
        "rows_received": rows_received,
        "rows_accepted": rows_accepted,
        "rows_rejected": rows_rejected,
        "total_errors": total_errors_count,
        "total_warnings": total_warnings_count,
        "errors": capped_errors,
        "warnings": capped_warnings,
        "source_metadata": source_meta,
    }


def reset_platform_data(
    db: Session,
    scope: str = "calculations",
    preserve_controls: bool = True,
    preserve_inventory: bool = True,
    reseed_sample_data: bool = False,
    tenant_id: str = "default",
) -> dict[str, Any]:
    """Wipe operational and calculated datasets, leaving user accounts and tenants intact.

    Supports two explicit scopes (Option B):
    - 'calculations': Soft reset. Clears all calculated risk simulations, assessments, recommendations,
      refreshes, and scenarios to ₹0. Preserves all uploaded assets, vulnerabilities, datasets, and controls.
    - 'factory': Hard reset. Wipes all operational inventory (assets, vulns), datasets, and calculations
      to 0 rows. Preserves tenants, users, and optionally baseline controls catalog.
    """
    from backend.app.models import (
        Assessment,
        AssetRecord,
        VulnerabilityRecord,
        Dataset,
        IncidentAssumptionRecord,
        BusinessServiceRecord,
        DowntimeAssumptionRecord,
        RecommendationRecord,
        FrameworkMappingRecord,
        ControlMaturityRecord,
        MonitoringEventRecord,
        MonitoringAlertRecord,
        MonitoringExecutionRecord,
        RiskRefreshRecord,
        ScenarioRecord,
        ModelDriftRecord,
        WebhookDeliveryRecord,
        WebhookEventRecord,
        Control,
    )

    is_soft_reset = (scope == "calculations" or preserve_inventory is True) and not reseed_sample_data

    if is_soft_reset:
        # Clear only calculation & simulation results; preserve uploaded inventory records
        models_to_clear = [
            Assessment,
            RecommendationRecord,
            ScenarioRecord,
            RiskRefreshRecord,
            ModelDriftRecord,
            MonitoringEventRecord,
            MonitoringAlertRecord,
            MonitoringExecutionRecord,
            WebhookDeliveryRecord,
            WebhookEventRecord,
        ]
    else:
        # Hard wipe: clear all operational tables
        models_to_clear = [
            Assessment,
            AssetRecord,
            VulnerabilityRecord,
            Dataset,
            IncidentAssumptionRecord,
            BusinessServiceRecord,
            DowntimeAssumptionRecord,
            RecommendationRecord,
            FrameworkMappingRecord,
            ControlMaturityRecord,
            MonitoringEventRecord,
            MonitoringAlertRecord,
            MonitoringExecutionRecord,
            RiskRefreshRecord,
            ScenarioRecord,
            ModelDriftRecord,
            WebhookDeliveryRecord,
            WebhookEventRecord,
        ]
        if not preserve_controls:
            models_to_clear.append(Control)

    cleared_counts: dict[str, int] = {}
    for model in models_to_clear:
        try:
            count = db.query(model).count()
            db.query(model).delete(synchronize_session=False)
            cleared_counts[model.__tablename__] = count
        except Exception:
            pass

    db.commit()

    reseeded = False
    if reseed_sample_data:
        sample_dir = Path(__file__).resolve().parent.parent.parent.parent / "data" / "sample"
        # 1. assets
        assets_csv = sample_dir / "assets.csv"
        if assets_csv.exists():
            with open(assets_csv, "rb") as f:
                process_csv_upload(
                    db=db,
                    content_bytes=f.read(),
                    filename="assets.csv",
                    content_type="text/csv",
                    dataset_type="assets",
                    source_name="Sample Enterprise Inventory",
                    source_type="asset_inventory",
                    data_label="synthetic",
                    allow_partial=True,
                )
        # 2. vulnerabilities
        vulns_csv = sample_dir / "vulnerabilities.csv"
        if vulns_csv.exists():
            with open(vulns_csv, "rb") as f:
                process_csv_upload(
                    db=db,
                    content_bytes=f.read(),
                    filename="vulnerabilities.csv",
                    content_type="text/csv",
                    dataset_type="vulnerabilities",
                    source_name="Sample Scanner Feed",
                    source_type="vulnerability_scanner",
                    data_label="synthetic",
                    allow_partial=True,
                )
        # 3. controls
        controls_csv = sample_dir / "controls.csv"
        if controls_csv.exists() and not preserve_controls:
            with open(controls_csv, "rb") as f:
                process_csv_upload(
                    db=db,
                    content_bytes=f.read(),
                    filename="controls.csv",
                    content_type="text/csv",
                    dataset_type="controls",
                    source_name="Sample Controls Catalog",
                    source_type="security_controls",
                    data_label="observed",
                    allow_partial=True,
                )
        # 4. incident_assumptions
        inc_csv = sample_dir / "incident_assumptions.csv"
        if inc_csv.exists():
            with open(inc_csv, "rb") as f:
                process_csv_upload(
                    db=db,
                    content_bytes=f.read(),
                    filename="incident_assumptions.csv",
                    content_type="text/csv",
                    dataset_type="incident_assumptions",
                    source_name="Sample Loss Assumptions",
                    source_type="loss_model",
                    data_label="user_assumption",
                    allow_partial=True,
                )
        # 5. business_services
        services_csv = sample_dir / "business_services.csv"
        if services_csv.exists():
            with open(services_csv, "rb") as f:
                process_csv_upload(
                    db=db,
                    content_bytes=f.read(),
                    filename="business_services.csv",
                    content_type="text/csv",
                    dataset_type="business_services",
                    source_name="Sample Service Architecture",
                    source_type="business_catalog",
                    data_label="observed",
                    allow_partial=True,
                )
        # 6. downtime_assumptions
        downtime_csv = sample_dir / "downtime_assumptions.csv"
        if downtime_csv.exists():
            with open(downtime_csv, "rb") as f:
                process_csv_upload(
                    db=db,
                    content_bytes=f.read(),
                    filename="downtime_assumptions.csv",
                    content_type="text/csv",
                    dataset_type="downtime_assumptions",
                    source_name="Sample Outage Models",
                    source_type="financial_model",
                    data_label="user_assumption",
                    allow_partial=True,
                )
        # 7. framework_mappings
        mappings_csv = sample_dir / "framework_mappings.csv"
        if mappings_csv.exists():
            with open(mappings_csv, "rb") as f:
                process_csv_upload(
                    db=db,
                    content_bytes=f.read(),
                    filename="framework_mappings.csv",
                    content_type="text/csv",
                    dataset_type="framework_mappings",
                    source_name="NIST CSF 2.0 Mapping Matrix",
                    source_type="governance_matrix",
                    data_label="observed",
                    allow_partial=True,
                )
        # 8. Seed baseline Assessment
        if db.query(Assessment).count() == 0:
            baseline_assessment = Assessment(
                tenant_id=tenant_id,
                timestamp=datetime.now(timezone.utc),
                lef=0.85,
                lm_mean=12.5,
                lm_std=1.25,
                eal=1038560.22,
                var_95=5642710.38,
                cvar_95=14287288.91,
                asset_id=None,
                is_latest=True,
                trigger_reason="baseline_seed",
            )
            db.add(baseline_assessment)
            db.commit()

        reseeded = True

    if reseeded:
        msg = "Platform data successfully reset. Standard reference sample datasets reloaded."
    elif is_soft_reset:
        msg = "Calculation results and simulations cleared to ₹0. Asset inventory and vulnerability records preserved."
    else:
        msg = "Full factory wipe complete. All operational inventory, datasets, and calculations cleared to 0 rows. Ready for new dataset uploads."

    return {
        "status": "success",
        "message": msg,
        "cleared_tables": cleared_counts,
        "reseeded": reseeded,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
