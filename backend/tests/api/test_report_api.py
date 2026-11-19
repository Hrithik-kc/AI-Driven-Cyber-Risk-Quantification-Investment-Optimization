"""API integration tests for FR-18: Export endpoints."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)

SAMPLE_EXPORT_PAYLOAD = {
    "title": "Quarterly Cyber Risk Posture Report",
    "assessment": {
        "scenario_name": "Ransomware on Crown Jewels",
        "lef": 0.25,
        "lm_mean": 500000.0,
        "lm_std": 1.2,
        "eal": 125000.0,
        "var_95": 450000.0,
        "cvar_95": 680000.0,
        "iterations": 10000,
        "data_label": "user_assumption",
    },
    "optimization": {
        "status": "Optimal",
        "is_feasible": True,
        "budget": 50000.0,
        "total_cost": 45000.0,
        "remaining_budget": 5000.0,
        "baseline_eal": 125000.0,
        "residual_eal": 50000.0,
        "estimated_eal_reduction": 75000.0,
        "baseline_var": 450000.0,
        "residual_var": 180000.0,
        "var_reduction": 270000.0,
        "baseline_cvar": 680000.0,
        "residual_cvar": 272000.0,
        "cvar_reduction": 408000.0,
        "rationale": "Recommended portfolio minimizes residual EAL to $50,000.00 within $50,000.00 budget.",
        "selected_controls": [
            {
                "id": "CTRL-01",
                "name": "MFA Enforcement",
                "cost": 15000.0,
                "effectiveness": 0.35,
                "eal_reduction": 43750.0,
                "rationale": "Mandatory control constraint",
            }
        ],
        "data_label": "simulated",
    },
}


def test_export_csv_endpoint():
    response = client.post("/api/reports/export/csv", json=SAMPLE_EXPORT_PAYLOAD)
    assert response.status_code == 200
    assert "text/csv" in response.headers["content-type"]
    assert "attachment; filename=" in response.headers["content-disposition"]
    body = response.text
    assert "Ransomware on Crown Jewels" in body
    assert "MFA Enforcement" in body
    assert "Notice: Outputs are decision-support estimates" in body


def test_export_pdf_endpoint():
    response = client.post("/api/reports/export/pdf", json=SAMPLE_EXPORT_PAYLOAD)
    assert response.status_code == 200
    assert "application/pdf" in response.headers["content-type"]
    assert "attachment; filename=" in response.headers["content-disposition"]
    assert response.content.startswith(b"%PDF-")


def test_export_historical_assessment_csv_and_pdf():
    # First, run an assessment to ensure at least one record exists in DB
    assess_res = client.post(
        "/api/assess",
        json={"lef": 0.2, "lm_mean": 200000.0, "lm_std": 0.5},
    )
    assert assess_res.status_code == 200

    # Get the latest assessment ID from dashboard
    dash_res = client.get("/api/dashboard")
    assert dash_res.status_code == 200
    history = dash_res.json()
    assert len(history) > 0
    if isinstance(history, dict) and "executive" in history:
        latest_id = history["executive"]["assessment_id"]
        eal_val = str(history["executive"]["metrics"]["baseline_eal"]["value"])
    else:
        latest_id = history[-1]["id"]
        eal_val = str(history[-1]["eal"])

    # Export this assessment as CSV
    csv_res = client.get(f"/api/reports/export/assessment/{latest_id}/csv")
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert "200000" in csv_res.text or eal_val in csv_res.text

    # Export this assessment as PDF
    pdf_res = client.get(f"/api/reports/export/assessment/{latest_id}/pdf")
    assert pdf_res.status_code == 200
    assert "application/pdf" in pdf_res.headers["content-type"]
    assert pdf_res.content.startswith(b"%PDF-")


def test_export_nonexistent_assessment_returns_404():
    res = client.get("/api/reports/export/assessment/999999/csv")
    assert res.status_code == 404

