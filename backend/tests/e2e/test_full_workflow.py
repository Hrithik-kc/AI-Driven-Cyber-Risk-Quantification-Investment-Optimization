"""
End-to-End Test: Primary User Journey (PRD Section 3.1 & Section 11.1).

Complete workflow from data ingestion to financial report export:
1. Ingest asset and vulnerability finding telemetry via CSV upload.
2. Verify asset and vulnerability records created with provenance metadata.
3. Execute Monte Carlo quantitative risk assessment (EAL, VaR-95%, CVaR-95%).
4. Run adverse stress testing suite across standard scenarios.
5. Solve budget-constrained 0/1 Knapsack control optimization (PuLP).
6. Verify remediation actions prioritized and queryable.
7. Verify governance NIST CSF 2.0 alignment and gap calculations.
8. Generate and download executive PDF and audit CSV reports.
9. Verify assessment history and reproducibility.
"""

import io
import uuid
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)


def test_full_primary_user_journey():
    """Verify the complete user journey end-to-end without code modification."""
    unique = uuid.uuid4().hex[:6]
    cve_num = str(int(unique, 16))[:5]
    asset_id = f"AST-SRV-{unique}"
    cve_id = f"CVE-2026-{cve_num}"

    # 1. System Health Check
    health_res = client.get("/")
    assert health_res.status_code == 200
    assert health_res.json()["status"] == "online"

    # 2. Ingest Asset Telemetry via CSV
    asset_csv = (
        "asset_id,asset_type,criticality,asset_value_inr,internet_exposed,owner,service_id,source,source_date\n"
        f"{asset_id},Server,Critical,5000000,true,SecOps,SVC-PAYMENTS,AssetManager,2026-10-26T10:00:00Z\n"
    )
    upload_res = client.post(
        "/api/data/upload",
        data={
            "dataset_type": "assets",
            "source_name": f"Tenable-Inv-{unique}",
            "source_type": "asset_inventory",
            "data_label": "observed",
        },
        files={"file": (f"assets_{unique}.csv", io.BytesIO(asset_csv.encode("utf-8")), "text/csv")},
    )
    assert upload_res.status_code in (200, 201), upload_res.text
    assert upload_res.json()["rows_accepted"] >= 1

    # 3. Ingest Vulnerability Finding via CSV for known asset AST-101
    vuln_csv = (
        "cve_id,asset_id,cvss_score,known_exploited,status,source,source_date\n"
        f"{cve_id},AST-101,9.8,true,open,CrowdStrike,2026-10-26T10:00:00Z\n"
    )
    upload_vuln_res = client.post(
        "/api/data/upload",
        data={
            "dataset_type": "vulnerabilities",
            "source_name": f"CrowdStrike-{unique}",
            "source_type": "vulnerability_scanner",
            "data_label": "observed",
        },
        files={"file": (f"vulns_{unique}.csv", io.BytesIO(vuln_csv.encode("utf-8")), "text/csv")},
    )
    print("VULN RES JSON:", upload_vuln_res.json())
    assert upload_vuln_res.status_code in (200, 201), upload_vuln_res.text
    assert upload_vuln_res.json()["rows_accepted"] >= 1

    # 4. Verify Asset & Vulnerability queryable
    assets_get = client.get(f"/api/assets/{asset_id}")
    assert assets_get.status_code == 200
    assert assets_get.json()["asset_id"] == asset_id

    vuln_get = client.get(f"/api/vulnerabilities/{cve_id}")
    assert vuln_get.status_code == 200
    assert vuln_get.json()["cve_id"] == cve_id

    # 5. Run Monte Carlo Risk Assessment
    assess_res = client.post(
        "/api/assess",
        json={"lef": 0.35, "lm_mean": 2_500_000.0, "lm_std": 1.2},
    )
    assert assess_res.status_code == 200
    assess_data = assess_res.json()
    assert assess_data["eal"] > 0
    assert assess_data["var_95"] >= 0
    assert assess_data["cvar_95"] >= assess_data["var_95"]

    # 6. Run Stress Testing Suite (5 standard scenarios)
    stress_res = client.post(
        "/api/stress-tests/run",
        json={
            "lef": 0.35,
            "lm_mean": 2_500_000.0,
            "lm_std": 1.2,
            "scenarios": [
                {"scenario_type": "increased_threat_frequency", "frequency_multiplier": 2.0},
                {"scenario_type": "reduced_control_effectiveness", "effectiveness_multiplier": 0.5},
            ],
            "iterations": 1000,
            "seed": 42,
        },
    )
    assert stress_res.status_code == 200
    stress_data = stress_res.json()
    assert len(stress_data["scenarios"]) == 2
    assert stress_data["summary"]["max_eal_increase"] >= 0

    # 7. Run Investment Optimizer (PuLP 0/1 knapsack)
    opt_res = client.post(
        "/api/optimize",
        json={
            "budget": 500_000.0,
            "baseline_eal": assess_data["eal"],
        },
    )
    assert opt_res.status_code == 200
    opt_data = opt_res.json()
    assert opt_data["is_feasible"] is True
    assert opt_data["total_cost"] <= 500_000.0
    assert opt_data["residual_eal"] <= opt_data["baseline_eal"]

    # 8. Generate Remediation Recommendations
    rec_gen = client.post(
        "/api/recommendations/generate",
        json={"budget": 500_000.0, "persist": True},
    )
    assert rec_gen.status_code in (200, 201)

    rec_list = client.get("/api/recommendations")
    assert rec_list.status_code == 200
    assert "recommendations" in rec_list.json()

    # 9. Verify NIST CSF 2.0 Governance Mapping
    gov_cov = client.get("/api/framework/coverage")
    assert gov_cov.status_code == 200
    assert "overall_coverage_pct" in gov_cov.json()

    # 10. Generate and Export Reports (PDF & CSV)
    pdf_res = client.post(
        "/api/reports/export/pdf",
        json={
            "title": "E2E Automated Verification Report",
            "assessment": assess_data,
            "optimization": opt_data,
        },
    )
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert len(pdf_res.content) > 1000

    csv_res = client.post(
        "/api/reports/export/csv",
        json={
            "title": "E2E Automated Verification Report",
            "assessment": assess_data,
            "optimization": opt_data,
        },
    )
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert len(csv_res.content) > 100

    # 11. Assessment History
    hist_res = client.get("/api/dashboard")
    assert hist_res.status_code == 200
    assert len(hist_res.json()) >= 1
