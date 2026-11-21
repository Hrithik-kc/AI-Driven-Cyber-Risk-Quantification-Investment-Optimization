"""Report Service — Orchestration for CSV & PDF exports (FR-18).

Coordinates between DB models, risk quantification metrics, optimization results,
inventory telemetry, and tabular/document export formatting.

Per PRD v2.1 & .agents/rules:
- Reports must carry explicit data honesty labels (observed, imported, user_assumption, synthetic, predicted).
- Disclaimers must be prominently displayed (outputs are decision-support estimates,
  not compliance certificates or validated loss predictions).
- Currency is strictly standardized to Indian Rupees (INR / ₹) with exact calculation fidelity.
"""

from __future__ import annotations

import csv
import io
import os
from datetime import datetime, timezone
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

HAS_ARIAL = False
for p in ["C:/Windows/Fonts/arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/Library/Fonts/Arial.ttf"]:
    if os.path.exists(p):
        try:
            pdfmetrics.registerFont(TTFont("CustomSans", p))
            bold_p = p.replace("arial.ttf", "arialbd.ttf").replace("DejaVuSans.ttf", "DejaVuSans-Bold.ttf")
            if os.path.exists(bold_p):
                pdfmetrics.registerFont(TTFont("CustomSans-Bold", bold_p))
            else:
                pdfmetrics.registerFont(TTFont("CustomSans-Bold", p))
            HAS_ARIAL = True
            break
        except Exception:
            pass

FONT_REGULAR = "CustomSans" if HAS_ARIAL else "Helvetica"
FONT_BOLD = "CustomSans-Bold" if HAS_ARIAL else "Helvetica-Bold"

MANDATORY_DISCLAIMER = (
    "Notice: Outputs are decision-support estimates requiring qualified human review. "
    "Not a compliance certification or validated loss prediction."
)


def _fmt_inr(val: Any) -> str:
    """Format numeric values as clean Indian Rupee strings."""
    if isinstance(val, (int, float)):
        return f"₹{val:,.2f}" if HAS_ARIAL else f"INR {val:,.2f}"
    return str(val) if val is not None else "N/A"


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
    writer.writerow(["Loss Event Frequency (LEF)", data.get("lef", "N/A"), "Annual events (Poisson lambda)"])
    writer.writerow(["Loss Magnitude Mean", data.get("lm_mean", "N/A"), "INR (Lognormal mu)"])
    writer.writerow(["Loss Magnitude Std Dev", data.get("lm_std", "N/A"), "Lognormal sigma"])
    writer.writerow(["Monte Carlo Iterations", data.get("iterations", "10,000"), "Iterations run"])
    writer.writerow([])

    writer.writerow(["QUANTIFIED RISK METRIC", "ESTIMATED VALUE (INR)", "DESCRIPTION"])
    eal = data.get("eal", 0.0)
    var_95 = data.get("var_95", 0.0)
    cvar_95 = data.get("cvar_95", 0.0)
    writer.writerow(["Expected Annual Loss (EAL)", f"{eal:,.2f}" if isinstance(eal, (int, float)) else eal, "Mean annual modeled financial loss"])
    writer.writerow(["Value at Risk (VaR-95%)", f"{var_95:,.2f}" if isinstance(var_95, (int, float)) else var_95, "95th percentile annual loss threshold"])
    writer.writerow(["Conditional VaR (CVaR-95%)", f"{cvar_95:,.2f}" if isinstance(cvar_95, (int, float)) else cvar_95, "Expected Shortfall in worst 5% tail events"])
    writer.writerow([])

    # Optional Inventory & Telemetry Summary if provided
    inv = data.get("inventory_summary")
    if inv:
        writer.writerow(["OBSERVED INVENTORY & TELEMETRY SUMMARY", "COUNT", "POSTURE"])
        writer.writerow(["Total Enterprise Assets", inv.get("total_assets", "N/A"), "Monitored in inventory"])
        writer.writerow(["Critical Tier-1 Assets", inv.get("critical_assets", "N/A"), "Crown jewels"])
        writer.writerow(["Discovered CVE Vulnerabilities", inv.get("total_vulnerabilities", "N/A"), "Active scanner telemetry"])
        writer.writerow(["CISA Known Exploited (KEV)", inv.get("known_exploited_vulnerabilities", "N/A"), "Weaponized in wild"])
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

    writer.writerow(["PORTFOLIO FINANCIAL SUMMARY", "AMOUNT (INR)"])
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
    writer.writerow(["Control ID", "Control Name", "Cost (INR)", "Effectiveness", "EAL Reduction (INR)", "Selection Rationale"])
    for c in data.get("selected_controls", []):
        cid = c.get("id", "N/A")
        name = c.get("name", "N/A")
        c_cost = c.get("cost", 0.0)
        eff = c.get("effectiveness", 0.0)
        red = c.get("eal_reduction", 0.0)
        rat = str(c.get("rationale", "")).replace("$", "Rs. ")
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
    inventory_summary: dict[str, Any] | None = None,
) -> str:
    """Combine quantitative risk assessment and investment optimization into a single CSV."""
    parts: list[str] = []
    if assessment_data:
        # Merge inventory summary into assessment data if present
        merged_assess = dict(assessment_data)
        if inventory_summary:
            merged_assess["inventory_summary"] = inventory_summary
        parts.append(generate_risk_assessment_csv(merged_assess))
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
    inventory_summary: dict[str, Any] | None = None,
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
        fontName=FONT_BOLD,
        fontSize=18,
        leading=22,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "ReportSubtitle",
        parent=styles["Normal"],
        fontName=FONT_REGULAR,
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#64748b"),
        spaceAfter=12,
    )
    heading_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontName=FONT_BOLD,
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#1e293b"),
        spaceBefore=10,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "BodyDark",
        parent=styles["Normal"],
        fontName=FONT_REGULAR,
        fontSize=8,
        leading=10,
        textColor=colors.HexColor("#334155"),
    )
    disclaimer_style = ParagraphStyle(
        "Disclaimer",
        parent=styles["Normal"],
        fontName=FONT_REGULAR,
        fontSize=7.5,
        leading=10,
        textColor=colors.HexColor("#64748b"),
    )

    story: list[Any] = []

    # Title & Header Metadata
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    story.append(Paragraph(title, title_style))
    story.append(Paragraph(f"Generated: {now_str} &nbsp;|&nbsp; Currency: INR (₹) &nbsp;|&nbsp; Decision Support Prototype", subtitle_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#cbd5e1"), spaceAfter=10))

    # SECTION 1: Observed Organizational Topology & Threat Telemetry (if available)
    if inventory_summary:
        story.append(Paragraph("1. Observed Enterprise Asset & Threat Telemetry", heading_style))
        tot_assets = inventory_summary.get("total_assets", 0)
        crit_assets = inventory_summary.get("critical_assets", 0)
        tot_vulns = inventory_summary.get("total_vulnerabilities", 0)
        kev_vulns = inventory_summary.get("known_exploited_vulnerabilities", 0)

        inv_table_data = [
            ["Asset Inventory Scope", "Count", "Discovered Vulnerability Posture", "Count"],
            ["Total Monitored Assets", str(tot_assets), "Total Active CVE Vulnerabilities", str(tot_vulns)],
            ["Tier-1 Critical Assets", str(crit_assets), "CISA Known Exploited Flaws (KEV)", str(kev_vulns)],
        ]
        t_inv = Table(inv_table_data, colWidths=[170, 100, 170, 100])
        t_inv.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
            ("FONTNAME", (0, 0), (-1, 0), FONT_BOLD),
            ("FONTNAME", (0, 1), (-1, -1), FONT_REGULAR),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ]))
        story.append(t_inv)
        story.append(Spacer(1, 10))

    # SECTION 2: Quantitative Risk Assessment (Monte Carlo Simulation)
    if assessment_data:
        sec_num = "2" if inventory_summary else "1"
        story.append(Paragraph(f"{sec_num}. Quantitative Risk Assessment (Monte Carlo FAIR Engine)", heading_style))

        eal = assessment_data.get("eal", 0.0)
        var_95 = assessment_data.get("var_95", 0.0)
        cvar_95 = assessment_data.get("cvar_95", 0.0)
        lef = assessment_data.get("lef", 0.0)
        lm_mean = assessment_data.get("lm_mean", 0.0)
        data_label = assessment_data.get("data_label", "observed_historical")

        metrics_table_data = [
            ["Risk Metric / Parameter", "Value (INR)", "Methodology / Interpretation"],
            ["Expected Annual Loss (EAL)", _fmt_inr(eal), "Annualized mean monetary loss from Monte Carlo draws"],
            ["Value at Risk (VaR-95%)", _fmt_inr(var_95), "95% probability annual cyber loss will not exceed this threshold"],
            ["Conditional VaR (CVaR-95%)", _fmt_inr(cvar_95), "Expected shortfall severity across worst 5% catastrophic tail events"],
            ["Loss Event Frequency (LEF)", f"{lef}", "Poisson annual breach arrival rate lambda"],
            ["Loss Magnitude Mean (LM)", _fmt_inr(lm_mean), "LogNormal distribution central severity per breach incident"],
            ["Data Provenance Classification", f"[{data_label}]", "Formal honesty label verifying calculated data integrity"],
        ]

        t1 = Table(metrics_table_data, colWidths=[170, 120, 250])
        t1.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
            ("FONTNAME", (0, 0), (-1, 0), FONT_BOLD),
            ("FONTNAME", (0, 1), (-1, -1), FONT_REGULAR),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
        ]))
        story.append(t1)
        story.append(Spacer(1, 12))

    # SECTION 3: Control Optimization & Portfolio Allocation
    if optimization_data:
        sec_num = "3" if inventory_summary else "2"
        story.append(Paragraph(f"{sec_num}. Budget-Constrained Security Investment Portfolio", heading_style))

        status = optimization_data.get("status", "Optimal")
        budget = optimization_data.get("budget", 0.0)
        cost = optimization_data.get("total_cost", 0.0)
        remaining = optimization_data.get("remaining_budget", 0.0)
        red_eal = optimization_data.get("estimated_eal_reduction", 0.0)
        res_eal = optimization_data.get("residual_eal", 0.0)
        rosi = optimization_data.get("rosi", 0.0)

        opt_summary_data = [
            ["Status", "Budget Cap", "Portfolio Cost", "Unspent Budget", "EAL Reduction", "Residual EAL"],
            [
                status,
                _fmt_inr(budget),
                _fmt_inr(cost),
                _fmt_inr(remaining),
                f"-{_fmt_inr(red_eal)}",
                _fmt_inr(res_eal),
            ],
        ]
        t2 = Table(opt_summary_data, colWidths=[65, 95, 95, 95, 95, 95])
        t2.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f8fafc")),
            ("FONTNAME", (0, 0), (-1, 0), FONT_BOLD),
            ("FONTNAME", (0, 1), (-1, -1), FONT_REGULAR),
            ("FONTSIZE", (0, 0), (-1, -1), 7.5),
            ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(t2)
        story.append(Spacer(1, 8))

        # Selected controls table
        controls = optimization_data.get("selected_controls", [])
        if controls:
            story.append(Paragraph("Selected Candidate Controls (MILP Knapsack Optimization):", body_style))
            ctrl_rows = [["ID", "Security Control Name", "Cost (INR)", "Effectiveness", "Risk Reduction", "Rationale"]]
            for c in controls:
                c_cost = c.get("cost", 0.0)
                eff = c.get("effectiveness", 0.0)
                red = c.get("eal_reduction", 0.0)
                rat = str(c.get("rationale", "")).replace("$", "₹")
                ctrl_rows.append([
                    str(c.get("id", "")),
                    Paragraph(str(c.get("name", "")), body_style),
                    _fmt_inr(c_cost),
                    f"{eff * 100:.1f}%" if isinstance(eff, (int, float)) else str(eff),
                    f"-{_fmt_inr(red)}" if red else "—",
                    Paragraph(rat, body_style),
                ])

            t3 = Table(ctrl_rows, colWidths=[25, 160, 75, 55, 65, 160])
            t3.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
                ("FONTNAME", (0, 0), (-1, 0), FONT_BOLD),
                ("FONTNAME", (0, 1), (-1, -1), FONT_REGULAR),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]))
            story.append(t3)
        else:
            story.append(Paragraph("<i>No candidate controls selected within current budget.</i>", body_style))

        story.append(Spacer(1, 10))

    # SECTION: Governance, Auditability & Mandatory Disclaimer
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#cbd5e1"), spaceAfter=8))
    story.append(Paragraph(f"<b>Governance & Auditability Notice:</b> {MANDATORY_DISCLAIMER}", disclaimer_style))

    doc.build(story)
    return buffer.getvalue()
