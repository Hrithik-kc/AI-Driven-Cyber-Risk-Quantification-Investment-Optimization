"""API integration tests for CSV ingestion, validation, and provenance (FR-02, 03, 04, 19)."""

import os
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"
SAMPLE_DIR = Path(__file__).resolve().parent.parent.parent.parent / "data" / "sample"


@pytest.fixture(autouse=True, scope="module")
def clean_test_database():
    """Ensure test runs start with clean ingestion tables."""
    from backend.app.database import SessionLocal, init_db
    init_db()
    from backend.app.models import Dataset, AssetRecord, VulnerabilityRecord, IncidentAssumptionRecord
    db = SessionLocal()
    try:
        db.query(VulnerabilityRecord).delete()
        db.query(AssetRecord).delete()
        db.query(IncidentAssumptionRecord).delete()
        db.query(Dataset).delete()
        db.commit()
    finally:
        db.close()


def test_missing_data_label_returns_422():
    # data_label is required with NO default
    with open(SAMPLE_DIR / "assets.csv", "rb") as f:
        res = client.post(
            "/api/data/upload",
            data={
                "dataset_type": "assets",
                "source_name": "Test Inventory",
                "source_type": "asset_inventory",
                # missing data_label
            },
            files={"file": ("assets.csv", f, "text/csv")},
        )
    assert res.status_code == 422


def test_invalid_data_label_returns_422():
    # data_label must be one of: observed, user_provided, synthetic, predicted
    with open(SAMPLE_DIR / "assets.csv", "rb") as f:
        res = client.post(
            "/api/data/upload",
            data={
                "dataset_type": "assets",
                "source_name": "Test Inventory",
                "source_type": "asset_inventory",
                "data_label": "unverified_guess",  # Invalid
            },
            files={"file": ("assets.csv", f, "text/csv")},
        )
    assert res.status_code == 422


def test_valid_assets_upload():
    with open(SAMPLE_DIR / "assets.csv", "rb") as f:
        content = f.read()
    res = client.post(
        "/api/data/upload",
        data={
            "dataset_type": "assets",
            "source_name": "Primary Asset Inventory",
            "source_type": "asset_inventory",
            "data_label": "synthetic",
        },
        files={"file": ("assets.csv", content, "text/csv")},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] in ("accepted", "accepted_with_warnings")
    assert data["dataset_type"] == "assets"
    assert data["rows_received"] == 20
    assert data["rows_accepted"] == 20
    assert data["rows_rejected"] == 0
    assert "dataset_id" in data
    assert "source_metadata" in data
    assert data["source_metadata"]["data_label"] == "synthetic"
    assert len(data["source_metadata"]["dataset_hash"]) == 64

    # Verify audit dataset endpoint
    dataset_id = data["dataset_id"]
    get_res = client.get(f"/api/data/datasets/{dataset_id}")
    assert get_res.status_code == 200
    audit_data = get_res.json()
    assert audit_data["id"] == dataset_id
    assert os.path.exists(audit_data["raw_path"])


def test_upload_same_file_twice_returns_duplicate_dataset():
    with open(SAMPLE_DIR / "assets.csv", "rb") as f:
        content = f.read()

    res2 = client.post(
        "/api/data/upload",
        data={
            "dataset_type": "assets",
            "source_name": "Primary Asset Inventory",
            "source_type": "asset_inventory",
            "data_label": "synthetic",
        },
        files={"file": ("assets.csv", content, "text/csv")},
    )
    assert res2.status_code == 200
    data = res2.json()
    assert data["status"] == "duplicate_dataset"
    assert data["rows_accepted"] == 0


def test_changed_content_creates_version_2_and_supersedes():
    # Upload version 1 of a distinct inventory
    content_v1 = (
        b"asset_id,asset_type,criticality,asset_value_inr,internet_exposed,source,source_date\n"
        b"AST-VER-1,server,Critical,10000000,true,AssetManager,2026-10-25T10:00:00Z\n"
    )
    res_v1 = client.post(
        "/api/data/upload",
        data={
            "dataset_type": "assets",
            "source_name": "Versioned Test Inventory",
            "source_type": "asset_inventory",
            "data_label": "synthetic",
        },
        files={"file": ("assets_v1.csv", content_v1, "text/csv")},
    )
    assert res_v1.status_code == 200
    assert res_v1.json()["source_metadata"]["dataset_version"] == 1

    # Upload version 2 (changed content, same source_name & dataset_type)
    content_v2 = (
        b"asset_id,asset_type,criticality,asset_value_inr,internet_exposed,source,source_date\n"
        b"AST-VER-2,server,High,8000000,false,AssetManager,2026-10-25T12:00:00Z\n"
    )
    res_v2 = client.post(
        "/api/data/upload",
        data={
            "dataset_type": "assets",
            "source_name": "Versioned Test Inventory",
            "source_type": "asset_inventory",
            "data_label": "synthetic",
        },
        files={"file": ("assets_v2.csv", content_v2, "text/csv")},
    )
    assert res_v2.status_code == 200
    data = res_v2.json()
    assert data["source_metadata"]["dataset_version"] == 2


def test_vulnerabilities_uploaded_with_unknown_asset_id_error():
    with open(FIXTURES_DIR / "unknown_asset.csv", "rb") as f:
        content = f.read()

    res = client.post(
        "/api/data/upload",
        data={
            "dataset_type": "vulnerabilities",
            "source_name": "Tenable Scanner",
            "source_type": "vulnerability_scanner",
            "data_label": "synthetic",
        },
        files={"file": ("unknown_asset.csv", content, "text/csv")},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "rejected"
    assert any("unknown asset_id" in e["message"].lower() for e in data["errors"])


def test_valid_vulnerabilities_upload():
    with open(SAMPLE_DIR / "vulnerabilities.csv", "rb") as f:
        content = f.read()

    res = client.post(
        "/api/data/upload",
        data={
            "dataset_type": "vulnerabilities",
            "source_name": "Tenable Scanner",
            "source_type": "vulnerability_scanner",
            "data_label": "synthetic",
        },
        files={"file": ("vulnerabilities.csv", content, "text/csv")},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] in ("accepted", "accepted_with_warnings")
    assert data["rows_accepted"] == 20


def test_valid_incident_assumptions_upload():
    with open(SAMPLE_DIR / "incident_assumptions.csv", "rb") as f:
        content = f.read()

    res = client.post(
        "/api/data/upload",
        data={
            "dataset_type": "incident_assumptions",
            "source_name": "Cyber Risk Team",
            "source_type": "manual_assumptions",
            "data_label": "user_provided",
        },
        files={"file": ("incident_assumptions.csv", content, "text/csv")},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] in ("accepted", "accepted_with_warnings")
    assert data["rows_accepted"] == 15


def test_bad_row_rejects_whole_file_atomically():
    with open(FIXTURES_DIR / "bad_cvss.csv", "rb") as f:
        content = f.read()

    res = client.post(
        "/api/data/upload",
        data={
            "dataset_type": "vulnerabilities",
            "source_name": "Scanner",
            "source_type": "vulnerability_scanner",
            "data_label": "synthetic",
            "allow_partial": "false",
        },
        files={"file": ("bad_cvss.csv", content, "text/csv")},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "rejected"
    assert data["rows_accepted"] == 0
    assert len(data["errors"]) > 0
    assert data["errors"][0]["row_number"] == 2
    assert data["errors"][0]["column"] == "cvss_score"


def test_allow_partial_accepts_valid_and_reports_rejected():
    mixed_content = (
        b"asset_id,asset_type,criticality,asset_value_inr,internet_exposed,source,source_date\n"
        b"AST-VALID-1,server,High,2000000,true,Test,2026-10-15T10:00:00Z\n"
        b"AST-INVALID-2,unknown_type,InvalidCrit,-500,maybe,Test,2026-10-15T10:00:00Z\n"
        b"AST-VALID-3,database,Critical,5000000,false,Test,2026-10-15T10:00:00Z\n"
    )
    res = client.post(
        "/api/data/upload",
        data={
            "dataset_type": "assets",
            "source_name": "Partial Test Source",
            "source_type": "asset_inventory",
            "data_label": "synthetic",
            "allow_partial": "true",
        },
        files={"file": ("partial_assets.csv", mixed_content, "text/csv")},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "accepted_with_warnings"
    assert data["rows_accepted"] == 2
    assert data["rows_rejected"] == 1
    assert len(data["errors"]) > 0


def test_file_level_rejections():
    # Empty file
    with open(FIXTURES_DIR / "empty.csv", "rb") as f:
        res_empty = client.post(
            "/api/data/upload",
            data={"dataset_type": "assets", "source_name": "S", "source_type": "T", "data_label": "synthetic"},
            files={"file": ("empty.csv", f, "text/csv")},
        )
    assert res_empty.status_code == 200
    assert res_empty.json()["status"] == "rejected"
    assert any(e["code"] == "EMPTY_FILE" for e in res_empty.json()["errors"])

    # Header only file
    with open(FIXTURES_DIR / "header_only.csv", "rb") as f:
        res_ho = client.post(
            "/api/data/upload",
            data={"dataset_type": "assets", "source_name": "S", "source_type": "T", "data_label": "synthetic"},
            files={"file": ("header_only.csv", f, "text/csv")},
        )
    assert res_ho.status_code == 200
    assert res_ho.json()["status"] == "rejected"
    assert any(e["code"] == "HEADER_ONLY_FILE" for e in res_ho.json()["errors"])

    # Secret column
    with open(FIXTURES_DIR / "secret_column.csv", "rb") as f:
        res_sec = client.post(
            "/api/data/upload",
            data={"dataset_type": "assets", "source_name": "S", "source_type": "T", "data_label": "synthetic"},
            files={"file": ("secret_column.csv", f, "text/csv")},
        )
    assert res_sec.status_code == 200
    assert res_sec.json()["status"] == "rejected"
    assert any(e["code"] == "SUSPECTED_SECRET_HEADER" for e in res_sec.json()["errors"])

    # Non-CSV extension
    with open(FIXTURES_DIR / "non_csv.txt", "rb") as f:
        res_non = client.post(
            "/api/data/upload",
            data={"dataset_type": "assets", "source_name": "S", "source_type": "T", "data_label": "synthetic"},
            files={"file": ("non_csv.txt", f, "text/plain")},
        )
    assert res_non.status_code == 200
    assert res_non.json()["status"] == "rejected"


def test_path_traversal_filename_neutralized():
    content = (
        b"asset_id,asset_type,criticality,asset_value_inr,internet_exposed,source,source_date\n"
        b"AST-TRAV-1,server,Low,50000,false,Test,2026-10-15T10:00:00Z\n"
    )
    res = client.post(
        "/api/data/upload",
        data={"dataset_type": "assets", "source_name": "S", "source_type": "T", "data_label": "synthetic"},
        files={"file": ("../../../../etc/passwd.csv", content, "text/csv")},
    )
    assert res.status_code == 200
    data = res.json()
    get_res = client.get(f"/api/data/datasets/{data['dataset_id']}")
    raw_path = get_res.json()["raw_path"]
    assert ".." not in raw_path
    assert "data" in raw_path and "raw_uploads" in raw_path


def test_random_binary_input_returns_clear_error_not_500():
    random_binary = os.urandom(1024)
    res = client.post(
        "/api/data/upload",
        data={"dataset_type": "assets", "source_name": "S", "source_type": "T", "data_label": "synthetic"},
        files={"file": ("random.csv", random_binary, "text/csv")},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "rejected"
    assert len(data["errors"]) > 0
    assert any("encoding" in e["code"].lower() or "binary" in e["message"].lower() for e in data["errors"])


def test_list_datasets_endpoint():
    res = client.get("/api/data/datasets")
    assert res.status_code == 200
    datasets = res.json()
    assert isinstance(datasets, list)
    assert len(datasets) > 0
    first = datasets[0]
    assert "dataset_type" in first
    assert "data_label" in first
    assert "dataset_version" in first
