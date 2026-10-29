"""Unit tests for FR-18: Export service (CSV & PDF)."""

from __future__ import annotations

import csv
import io
import pytest

from backend.app.services.report_service import (
    generate_risk_assessment_csv,
    generate_optimization_csv,
    generate_comprehensive_csv,
    generate_analysis_pdf,
    MANDATORY_DISCLAIMER,
)

SAMPLE_ASSESSMENT = {
    "scenario_name": "Ransomware on Crown Jewels",
    "lef": 0.25,
    "lm_mean": 500000.0,
    "lm_std": 1.2,
    "eal": 125000.0,
    "var_95": 450000.0,
    "cvar_95": 680000.0,
    "iterations": 10000,
    "data_label": "user_assumption",
}

SAMPLE_OPTIMIZATION = {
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
            "rationale": "Mandatory control constraint; Reduces EAL by $43,750.00 at cost $15,000.00",
        },
        {
            "id": "CTRL-02",
            "name": "EDR Deployment",
            "cost": 30000.0,
            "effectiveness": 0.25,
            "eal_reduction": 31250.0,
            "rationale": "Reduces EAL by $31,250.00 at cost $30,000.00",
        },
    ],
    "data_label": "simulated",
}


def test_generate_risk_assessment_csv_contains_metrics_and_disclaimer():
    csv_str = generate_risk_assessment_csv(SAMPLE_ASSESSMENT)
    assert isinstance(csv_str, str)
    assert MANDATORY_DISCLAIMER in csv_str
    assert "user_assumption" in csv_str
    assert "125,000" in csv_str or "125000" in csv_str
    assert "450,000" in csv_str or "450000" in csv_str
    assert "680,000" in csv_str or "680000" in csv_str

    # Verify parseable as CSV
    reader = list(csv.reader(io.StringIO(csv_str)))
    assert len(reader) > 3


def test_generate_optimization_csv_contains_portfolio_and_controls():
    csv_str = generate_optimization_csv(SAMPLE_OPTIMIZATION)
    assert isinstance(csv_str, str)
    assert MANDATORY_DISCLAIMER in csv_str
    assert "CTRL-01" in csv_str
    assert "MFA Enforcement" in csv_str
    assert "CTRL-02" in csv_str
    assert "EDR Deployment" in csv_str
    assert "45,000" in csv_str or "45000" in csv_str  # total cost
    assert "75,000" in csv_str or "75000" in csv_str  # reduction


def test_generate_comprehensive_csv_combines_sections():
    csv_str = generate_comprehensive_csv(
        assessment_data=SAMPLE_ASSESSMENT,
        optimization_data=SAMPLE_OPTIMIZATION,
    )
    assert "RISK QUANTIFICATION ASSESSMENT" in csv_str
    assert "INVESTMENT OPTIMIZATION" in csv_str
    assert MANDATORY_DISCLAIMER in csv_str


def test_generate_analysis_pdf_produces_valid_pdf_bytes():
    pdf_bytes = generate_analysis_pdf(
        assessment_data=SAMPLE_ASSESSMENT,
        optimization_data=SAMPLE_OPTIMIZATION,
        title="Executive Cyber Risk Report",
    )
    assert isinstance(pdf_bytes, bytes)
    assert len(pdf_bytes) > 1000
    # Standard PDF header check
    assert pdf_bytes.startswith(b"%PDF-")


def test_generate_analysis_pdf_handles_partial_data():
    # Only assessment
    pdf_bytes_1 = generate_analysis_pdf(assessment_data=SAMPLE_ASSESSMENT)
    assert pdf_bytes_1.startswith(b"%PDF-")

    # Only optimization
    pdf_bytes_2 = generate_analysis_pdf(optimization_data=SAMPLE_OPTIMIZATION)
    assert pdf_bytes_2.startswith(b"%PDF-")
