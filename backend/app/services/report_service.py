"""Report Service — Orchestration for CSV & PDF exports (FR-18).

Coordinates between DB models, risk quantification metrics, optimization results,
and tabular/document export formatting.

Per PRD v2.1 & .agents/rules:
- Reports must carry explicit data honesty labels (observed, imported, user_assumption, synthetic, predicted).
- Disclaimers must be prominently displayed (outputs are decision-support estimates,
  not compliance certificates or validated loss predictions).
"""

from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

MANDATORY_DISCLAIMER = (
    "Notice: Outputs are decision-support estimates requiring qualified human review. "
    "Not a compliance certification or validated loss prediction."
)


# ---------------------------------------------------------------------------
# CSV Export Generators
# ---------------------------------------------------------------------------

def generate_risk_assessment_csv(data: dict[str, Any]) -> str:
    """Generate a clean, structured CSV for a quantitative risk assessment."""
    out = io.StringIO()
    writer = csv.writer(out)

    timestamp = data.get("timestamp") or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    data_label = data.get("data_label", "user_assumption")

    writer.writerow(["CYBER RISK QUANTIFICATION ASSESSMENT REPORT"])
    writer.writerow(["Generated At", timestamp])
    writer.writerow(["Data Honesty Label", data_label])
    writer.writerow(["Scenario Name", data.get("scenario_name", "N/A")])
    writer.writerow([])

    writer.writerow(["INPUT PARAMETERS", "VALUE", "UNIT / NOTES"])
    writer.writerow(["Loss Event Frequency (LEF)", data.get("lef", "N/A"), "Annual events (Poisson λ)"])
    writer.writerow(["Loss Magnitude Mean", data.get("lm_mean", "N/A"), "$ (Lognormal μ)"])
    writer.writerow(["Loss Magnitude Std Dev", data.get("lm_std", "N/A"), "Lognormal σ"])
    writer.writerow(["Monte Carlo Iterations", data.get("iterations", "N/A"), "Iterations run"])
    writer.writerow([])

    writer.writerow(["QUANTIFIED RISK METRIC", "ESTIMATED VALUE ($)", "DESCRIPTION"])
    eal = data.get("eal", 0.0)
    var_95 = data.get("var_95", 0.0)
    cvar_95 = data.get("cvar_95", 0.0)
    writer.writerow(["Expected Annual Loss (EAL)", f"{eal:,.2f}" if isinstance(eal, (int, float)) else eal, "Mean annual modeled financial loss"])
    writer.writerow(["Value at Risk (VaR-95%)", f"{var_95:,.2f}" if isinstance(var_95, (int, float)) else var_95, "95th percentile annual loss threshold"])
    writer.writerow(["Conditional VaR (CVaR-95%)", f"{cvar_95:,.2f}" if isinstance(cvar_95, (int, float)) else cvar_95, "Expected Shortfall in worst 5% tail events"])
    writer.writerow([])

    writer.writerow(["GOVERNANCE & DISCLAIMER"])
    writer.writerow([MANDATORY_DISCLAIMER])

    return out.getvalue()


def generate_optimization_csv(data: dict[str, Any]) -> str:
    """Generate a structured CSV for investment optimization recommendations."""
    out = io.StringIO()
    writer = csv.writer(out)

    timestamp = data.get("timestamp") or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    data_label = data.get("data_label", "simulated")

    writer.writerow(["SECURITY INVESTMENT OPTIMIZATION REPORT"])
    writer.writerow(["Generated At", timestamp])
    writer.writerow(["Data Honesty Label", data_label])
    writer.writerow(["Optimization Status", data.get("status", "N/A")])
    writer.writerow(["Feasibility", "Feasible" if data.get("is_feasible", False) else "Infeasible"])
    writer.writerow([])

    writer.writerow(["PORTFOLIO FINANCIAL SUMMARY", "AMOUNT ($)"])
    budget = data.get("budget", 0.0)
    cost = data.get("total_cost", 0.0)
    remaining = data.get("remaining_budget", 0.0)
    base_eal = data.get("baseline_eal", 0.0)
    res_eal = data.get("residual_eal", 0.0)
    red_eal = data.get("estimated_eal_reduction", 0.0)

    writer.writerow(["Allocated Budget", f"{budget:,.2f}" if isinstance(budget, (int, float)) else budget])
    writer.writerow(["Total Selected Controls Cost", f"{cost:,.2f}" if isinstance(cost, (int, float)) else cost])
    writer.writerow(["Remaining Budget", f"{remaining:,.2f}" if isinstance(remaining, (int, float)) else remaining])
    writer.writerow(["Baseline EAL", f"{base_eal:,.2f}" if isinstance(base_eal, (int, float)) else base_eal])
    writer.writerow(["Estimated EAL Reduction", f"{red_eal:,.2f}" if isinstance(red_eal, (int, float)) else red_eal])
    writer.writerow(["Modeled Residual EAL", f"{res_eal:,.2f}" if isinstance(res_eal, (int, float)) else res_eal])

    if data.get("baseline_var") is not None:
        writer.writerow(["Baseline VaR-95%", f"{data['baseline_var']:,.2f}"])
        writer.writerow(["Residual VaR-95%", f"{data.get('residual_var', 0.0):,.2f}"])
        writer.writerow(["VaR-95% Reduction", f"{data.get('var_reduction', 0.0):,.2f}"])

    if data.get("baseline_cvar") is not None:
        writer.writerow(["Baseline CVaR-95%", f"{data['baseline_cvar']:,.2f}"])
        writer.writerow(["Residual CVaR-95%", f"{data.get('residual_cvar', 0.0):,.2f}"])
        writer.writerow(["CVaR-95% Reduction", f"{data.get('cvar_reduction', 0.0):,.2f}"])
    writer.writerow([])

    writer.writerow(["RECOMMENDED CONTROLS ALLOCATION"])
    writer.writerow(["Control ID", "Control Name", "Cost ($)", "Effectiveness", "EAL Reduction ($)", "Selection Rationale"])
    for c in data.get("selected_controls", []):
        cid = c.get("id", "N/A")
        name = c.get("name", "N/A")
        c_cost = c.get("cost", 0.0)
        eff = c.get("effectiveness", 0.0)
        red = c.get("eal_reduction", 0.0)
        rat = c.get("rationale", "")
        writer.writerow([
            cid,
            name,
            f"{c_cost:,.2f}" if isinstance(c_cost, (int, float)) else c_cost,
            f"{eff * 100:.1f}%" if isinstance(eff, (int, float)) else eff,
            f"{red:,.2f}" if isinstance(red, (int, float)) else red,
            rat,
        ])
    writer.writerow([])

    writer.writerow(["GOVERNANCE & DISCLAIMER"])
    writer.writerow([MANDATORY_DISCLAIMER])

    return out.getvalue()


def generate_comprehensive_csv(
    assessment_data: dict[str, Any] | None = None,
    optimization_data: dict[str, Any] | None = None,
) -> str:
    """Combine quantitative risk assessment and investment optimization into a single CSV."""
    parts: list[str] = []
    if assessment_data:
        parts.append(generate_risk_assessment_csv(assessment_data))
    if optimization_data:
        parts.append(generate_optimization_csv(optimization_data))
    if not parts:
        return generate_risk_assessment_csv({})
    return "\n" + ("=" * 80) + "\n\n".join(parts)


# ---------------------------------------------------------------------------
# PDF Export Generator (ReportLab)
# ---------------------------------------------------------------------------

def generate_analysis_pdf(
    assessment_data: dict[str, Any] | None = None,
    optimization_data: dict[str, Any] | None = None,
    title: str = "Cyber Risk Quantification & Optimization Report",
) -> bytes:
    """Generate a clean, executive PDF report containing risk metrics and control optimization."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36,
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=20,
        leading=24,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=6,
    )
    subtitle_style = ParagraphStyle(
        "ReportSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#64748b"),
        spaceAfter=14,
    )
    heading_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#1e293b"),
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "BodyDark",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#334155"),
    )
    disclaimer_style = ParagraphStyle(
        "Disclaimer",
        parent=styles["Italic"],
        fontName="Helvetica-Oblique",
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#64748b"),
    )

    story: list[Any] = []

    # Title & Metadata
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    story.append(Paragraph(title, title_style))
    story.append(Paragraph(f"Generated: {now_str} &nbsp;|&nbsp; Status: Decision-Support Only", subtitle_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#cbd5e1"), spaceAfter=14))

    # SECTION 1: Quantitative Risk Assessment
    if assessment_data:
        story.append(Paragraph("1. Quantitative Risk Assessment (Monte Carlo)", heading_style))

        eal = assessment_data.get("eal", 0.0)
        var_95 = assessment_data.get("var_95", 0.0)
        cvar_95 = assessment_data.get("cvar_95", 0.0)
        lef = assessment_data.get("lef", 0.0)
        lm_mean = assessment_data.get("lm_mean", 0.0)

        data_label = assessment_data.get("data_label", "user_assumption")

        metrics_table_data = [
            ["Metric", "Value", "Description"],
            ["Expected Annual Loss (EAL)", f"${eal:,.2f}" if isinstance(eal, (int, float)) else str(eal), "Mean modeled loss per year"],
            ["Value at Risk (VaR-95%)", f"${var_95:,.2f}" if isinstance(var_95, (int, float)) else str(var_95), "95% probability loss will not exceed this"],
            ["Conditional VaR (CVaR-95%)", f"${cvar_95:,.2f}" if isinstance(cvar_95, (int, float)) else str(cvar_95), "Expected loss in worst 5% tail scenarios"],
            ["Loss Event Frequency (LEF)", f"{lef}", "Modeled Poisson lambda (annual frequency)"],
            ["Loss Magnitude Mean", f"${lm_mean:,.2f}" if isinstance(lm_mean, (int, float)) else str(lm_mean), "LogNormal distribution median/mean"],
            ["Data Provenance Label", f"[{data_label}]", "Explicit honesty label per PRD v2.1"],
        ]

        t1 = Table(metrics_table_data, colWidths=[160, 110, 270])
        t1.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ]))
        story.append(t1)
        story.append(Spacer(1, 14))

    # SECTION 2: Control Optimization & Allocation
    if optimization_data:
        story.append(Paragraph("2. Control Investment Optimization Portfolio", heading_style))

        status = optimization_data.get("status", "Optimal")
        budget = optimization_data.get("budget", 0.0)
        cost = optimization_data.get("total_cost", 0.0)
        remaining = optimization_data.get("remaining_budget", 0.0)
        red_eal = optimization_data.get("estimated_eal_reduction", 0.0)
        res_eal = optimization_data.get("residual_eal", 0.0)

        opt_summary_data = [
            ["Status", "Budget", "Total Spend", "Remaining Budget", "EAL Reduction", "Residual EAL"],
            [
                status,
                f"${budget:,.2f}" if isinstance(budget, (int, float)) else str(budget),
                f"${cost:,.2f}" if isinstance(cost, (int, float)) else str(cost),
                f"${remaining:,.2f}" if isinstance(remaining, (int, float)) else str(remaining),
                f"${red_eal:,.2f}" if isinstance(red_eal, (int, float)) else str(red_eal),
                f"${res_eal:,.2f}" if isinstance(res_eal, (int, float)) else str(res_eal),
            ],
        ]
        t2 = Table(opt_summary_data, colWidths=[70, 90, 90, 100, 95, 95])
        t2.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f8fafc")),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(t2)
        story.append(Spacer(1, 10))

        # Selected controls table
        controls = optimization_data.get("selected_controls", [])
        if controls:
            story.append(Paragraph("Recommended Control Allocation:", body_style))
            ctrl_rows = [["ID", "Name", "Cost", "Effectiveness", "EAL Reduction", "Rationale"]]
            for c in controls:
                c_cost = c.get("cost", 0.0)
                eff = c.get("effectiveness", 0.0)
                red = c.get("eal_reduction", 0.0)
                ctrl_rows.append([
                    str(c.get("id", "")),
                    str(c.get("name", "")),
                    f"${c_cost:,.2f}" if isinstance(c_cost, (int, float)) else str(c_cost),
                    f"{eff * 100:.1f}%" if isinstance(eff, (int, float)) else str(eff),
                    f"${red:,.2f}" if isinstance(red, (int, float)) else str(red),
                    str(c.get("rationale", "")),
                ])

            t3 = Table(ctrl_rows, colWidths=[55, 110, 65, 65, 80, 165])
            t3.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]))
            story.append(t3)
        else:
            story.append(Paragraph("<i>No candidate controls selected.</i>", body_style))

        story.append(Spacer(1, 14))

    # SECTION 3: Governance, Provenance & Mandatory Disclaimer
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#cbd5e1"), spaceAfter=10))
    story.append(Paragraph(f"<b>Governance Notice:</b> {MANDATORY_DISCLAIMER}", disclaimer_style))

    doc.build(story)
    return buffer.getvalue()
