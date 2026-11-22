"""Asset Management Service (FR-06).

Provides querying, filtering, sorting, pagination, and lifecycle management
for organizational assets linked to business services and vulnerabilities.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from sqlalchemy.orm import Session
from sqlalchemy import desc, asc

from backend.app.models import AssetRecord, VulnerabilityRecord, BusinessServiceRecord, Dataset


def _serialize_asset(a: AssetRecord, vuln_count: int | None = None, service_name: str | None = None) -> dict[str, Any]:
    return {
        "id": a.id,
        "asset_id": a.asset_id,
        "asset_type": a.asset_type,
        "criticality": a.criticality,
        "asset_value_inr": a.asset_value_inr,
        "internet_exposed": a.internet_exposed,
        "owner": a.owner,
        "service_id": a.service_id,
        "service_name": service_name,
        "source": a.source,
        "source_date": a.source_date.isoformat() if a.source_date else None,
        "data_label": a.data_label,
        "dataset_id": a.dataset_id,
        "is_current": a.is_current,
        "open_vulnerabilities_count": vuln_count if vuln_count is not None else 0,
    }


def list_assets(
    db: Session,
    page: int = 1,
    page_size: int = 20,
    asset_type: str | None = None,
    criticality: str | None = None,
    internet_exposed: bool | None = None,
    service_id: str | None = None,
    owner: str | None = None,
    source: str | None = None,
    is_current: bool = True,
    sort_by: str = "criticality",
    sort_order: str = "desc",
    tenant_id: str | None = None,
) -> dict[str, Any]:
    """Retrieve filterable, sortable, paginated assets (FR-06 / FR-35)."""
    page = max(1, page)
    page_size = max(1, min(100, page_size))
    offset = (page - 1) * page_size

    query = db.query(AssetRecord)
    if tenant_id:
        query = query.filter(AssetRecord.tenant_id == tenant_id)
    if is_current is not None:
        query = query.filter(AssetRecord.is_current.is_(is_current))
    if asset_type:
        query = query.filter(AssetRecord.asset_type.ilike(f"%{asset_type}%"))
    if criticality:
        query = query.filter(AssetRecord.criticality == criticality)
    if internet_exposed is not None:
        query = query.filter(AssetRecord.internet_exposed.is_(internet_exposed))
    if service_id:
        query = query.filter(AssetRecord.service_id == service_id)
    if owner:
        query = query.filter(AssetRecord.owner.ilike(f"%{owner}%"))
    if source:
        query = query.filter(AssetRecord.source == source)

    total = query.count()

    # Sorting
    sort_col = AssetRecord.asset_id
    if sort_by == "asset_value_inr":
        sort_col = AssetRecord.asset_value_inr
    elif sort_by == "criticality":
        sort_col = AssetRecord.criticality
    elif sort_by == "asset_type":
        sort_col = AssetRecord.asset_type

    order_fn = desc if sort_order.lower() == "desc" else asc
    records = query.order_by(order_fn(sort_col)).offset(offset).limit(page_size).all()

    # Preload vulnerability counts per asset
    asset_ids = [r.asset_id for r in records]
    vuln_counts: dict[str, int] = {}
    if asset_ids:
        vulns = db.query(VulnerabilityRecord.asset_id).filter(
            VulnerabilityRecord.asset_id.in_(asset_ids),
            VulnerabilityRecord.is_current.is_(True),
            VulnerabilityRecord.status.in_(["open", "in_progress"]),
        ).all()
        for v in vulns:
            vuln_counts[v[0]] = vuln_counts.get(v[0], 0) + 1

    # Preload services
    service_ids = {r.service_id for r in records if r.service_id}
    service_names = {
        s.service_id: s.name
        for s in db.query(BusinessServiceRecord).filter(
            BusinessServiceRecord.service_id.in_(service_ids),
            BusinessServiceRecord.is_current.is_(True),
        ).all()
    } if service_ids else {}

    items = [
        _serialize_asset(r, vuln_counts.get(r.asset_id, 0), service_names.get(r.service_id))
        for r in records
    ]

    return {
        "status": "success",
        "total": total,
        "page": page,
        "page_size": page_size,
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": (total + page_size - 1) // page_size if total > 0 else 0,
        },
        "summary": {
            "total_assets": total,
            "critical_assets_count": (
                db.query(AssetRecord).filter(
                    AssetRecord.is_current.is_(True),
                    AssetRecord.criticality == "Critical",
                    *( [AssetRecord.tenant_id == tenant_id] if tenant_id else [] ),
                ).count()
            ),
            "internet_exposed_count": (
                db.query(AssetRecord).filter(
                    AssetRecord.is_current.is_(True),
                    AssetRecord.internet_exposed.is_(True),
                    *( [AssetRecord.tenant_id == tenant_id] if tenant_id else [] ),
                ).count()
            ),
        },
        "assets": items,
    }


def get_asset(db: Session, asset_id: str, tenant_id: str | None = None) -> dict[str, Any]:
    """Retrieve detailed asset record by asset_id with linked vulnerabilities."""
    q = db.query(AssetRecord).filter(AssetRecord.asset_id == asset_id)
    if tenant_id:
        q = q.filter(AssetRecord.tenant_id == tenant_id)
    asset = q.filter(AssetRecord.is_current.is_(True)).first()
    if not asset:
        asset = q.first()

    if not asset:
        raise LookupError(f"Asset '{asset_id}' not found.")

    vulns = db.query(VulnerabilityRecord).filter(
        VulnerabilityRecord.asset_id == asset_id,
        VulnerabilityRecord.is_current.is_(True),
    ).order_by(VulnerabilityRecord.cvss_score.desc()).all()

    service = None
    if asset.service_id:
        service = db.query(BusinessServiceRecord).filter(
            BusinessServiceRecord.service_id == asset.service_id,
            BusinessServiceRecord.is_current.is_(True),
        ).first()

    data = _serialize_asset(asset, len(vulns), service.name if service else None)
    data["vulnerabilities"] = [
        {
            "cve_id": v.cve_id,
            "cvss_score": v.cvss_score,
            "known_exploited": v.known_exploited,
            "status": v.status,
            "source": v.source,
        }
        for v in vulns
    ]
    return data


def create_asset(db: Session, data: dict[str, Any]) -> dict[str, Any]:
    """Create a new asset with validation (FR-06)."""
    asset_id = str(data.get("asset_id", "")).strip().upper()
    asset_type = str(data.get("asset_type", "")).strip()
    criticality = str(data.get("criticality", "Medium")).strip()

    if not asset_id:
        raise ValueError("Field 'asset_id' is required.")
    if not asset_type:
        raise ValueError("Field 'asset_type' is required.")

    valid_criticalities = {"Critical", "High", "Medium", "Low"}
    if criticality.capitalize() not in valid_criticalities:
        raise ValueError(f"Invalid criticality '{criticality}'. Must be one of {valid_criticalities}")
    criticality = criticality.capitalize()

    val_inr = float(data.get("asset_value_inr", 100000.0))
    if val_inr < 0:
        raise ValueError("asset_value_inr must be non-negative.")

    existing = db.query(AssetRecord).filter(
        AssetRecord.asset_id == asset_id, AssetRecord.is_current.is_(True)
    ).first()
    if existing:
        raise ValueError(f"Asset with asset_id '{asset_id}' already exists.")

    dataset_id = data.get("dataset_id")
    if not dataset_id:
        first_ds = db.query(Dataset).first()
        dataset_id = first_ds.id if first_ds else 1

    now = datetime.now(timezone.utc)
    tenant_id = str(data.get("tenant_id") or "default").strip()
    asset = AssetRecord(
        asset_id=asset_id,
        tenant_id=tenant_id,
        asset_type=asset_type,
        criticality=criticality,
        asset_value_inr=val_inr,
        internet_exposed=bool(data.get("internet_exposed", False)),
        owner=data.get("owner"),
        service_id=data.get("service_id"),
        source=str(data.get("source", "ManualEntry")),
        source_date=data.get("source_date") or now,
        data_label=str(data.get("data_label", "user_provided")),
        dataset_id=dataset_id,
        is_current=True,
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)

    try:
        from backend.app.services.webhook_service import emit_event
        emit_event(
            db,
            event_type="asset.created",
            payload={"asset_id": asset.asset_id, "asset_type": asset.asset_type, "criticality": asset.criticality},
            tenant_id=asset.tenant_id,
            dispatch_now=False,
        )
    except Exception:
        pass

    return _serialize_asset(asset, 0)


def update_asset(db: Session, asset_id: str, updates: dict[str, Any], tenant_id: str | None = None) -> dict[str, Any]:
    """Update asset fields."""
    q = db.query(AssetRecord).filter(AssetRecord.asset_id == asset_id)
    if tenant_id:
        q = q.filter(AssetRecord.tenant_id == tenant_id)
    asset = q.first()
    if not asset:
        raise LookupError(f"Asset '{asset_id}' not found.")

    if "criticality" in updates and updates["criticality"] is not None:
        crit = str(updates["criticality"]).capitalize()
        if crit not in {"Critical", "High", "Medium", "Low"}:
            raise ValueError("Criticality must be Critical, High, Medium, or Low.")
        asset.criticality = crit

    if "asset_value_inr" in updates and updates["asset_value_inr"] is not None:
        val = float(updates["asset_value_inr"])
        if val < 0:
            raise ValueError("asset_value_inr must be non-negative.")
        asset.asset_value_inr = val

    if "internet_exposed" in updates:
        asset.internet_exposed = bool(updates["internet_exposed"])
    if "owner" in updates:
        asset.owner = updates["owner"]
    if "service_id" in updates:
        asset.service_id = updates["service_id"]
    if "is_current" in updates:
        asset.is_current = bool(updates["is_current"])

    db.commit()
    db.refresh(asset)

    try:
        from backend.app.services.webhook_service import emit_event
        emit_event(
            db,
            event_type="asset.updated",
            payload={"asset_id": asset.asset_id, "criticality": asset.criticality, "asset_value_inr": asset.asset_value_inr},
            tenant_id=asset.tenant_id,
            dispatch_now=False,
        )
    except Exception:
        pass

    return get_asset(db, asset_id, tenant_id=asset.tenant_id)


def delete_asset(db: Session, asset_id: str, tenant_id: str | None = None) -> dict[str, Any]:
    """Deactivate asset record (FR-06)."""
    q = db.query(AssetRecord).filter(AssetRecord.asset_id == asset_id)
    if tenant_id:
        q = q.filter(AssetRecord.tenant_id == tenant_id)
    asset = q.first()
    if not asset:
        raise LookupError(f"Asset '{asset_id}' not found.")

    asset.is_current = False
    db.commit()

    try:
        from backend.app.services.webhook_service import emit_event
        emit_event(
            db,
            event_type="asset.deleted",
            payload={"asset_id": asset_id},
            tenant_id=asset.tenant_id,
            dispatch_now=False,
        )
    except Exception:
        pass

    return {"status": "deactivated", "asset_id": asset_id}

