"""Risk Refresh Engine (FR-23).

PURE calculation logic. No FastAPI or SQLAlchemy imports allowed here.
Provides deterministic risk impact calculation for updated asset and vulnerability data,
refresh trigger decision rules, and metric delta evaluation.
"""

from __future__ import annotations

import math
from typing import Any


def calculate_asset_risk_impact(
    asset_value: float,
    vulnerabilities: list[dict[str, Any]],
    baseline_lef: float = 0.2,
    baseline_lm_mean: float = 100_000.0,
    baseline_lm_std: float = 0.5,
    internet_exposed: bool = False,
    criticality: str = "Medium",
) -> tuple[float, float, float]:
    """Calculate adjusted (LEF, LM_mean, LM_std) based on an asset's vulnerabilities and exposure.

    Parameters
    ----------
    asset_value : float
        Assumed or observed asset value in INR.
    vulnerabilities : list[dict[str, Any]]
        List of vulnerability dicts with keys: 'cvss_score', 'known_exploited' / 'is_kev'.
    baseline_lef : float
        Baseline Annual Loss Event Frequency (0.0 to 1.0).
    baseline_lm_mean : float
        Baseline mean loss magnitude per incident ($/INR).
    baseline_lm_std : float
        Lognormal sigma parameter.
    internet_exposed : bool
        Whether the asset is exposed to the public internet.
    criticality : str
        Criticality level: 'Critical', 'High', 'Medium', 'Low'.

    Returns
    -------
    tuple[float, float, float]
        (adjusted_lef, adjusted_lm_mean, adjusted_lm_std)
    """
    if baseline_lef < 0.0 or baseline_lef > 1.0:
        raise ValueError(f"baseline_lef must be between 0.0 and 1.0, got {baseline_lef}")
    if asset_value < 0.0:
        raise ValueError(f"asset_value must be non-negative, got {asset_value}")
    if baseline_lm_mean <= 0.0:
        raise ValueError(f"baseline_lm_mean must be positive, got {baseline_lm_mean}")
    if baseline_lm_std < 0.0:
        raise ValueError(f"baseline_lm_std must be non-negative, got {baseline_lm_std}")

    crit_multiplier = {
        "critical": 1.5,
        "high": 1.25,
        "medium": 1.0,
        "low": 0.8,
    }.get(criticality.strip().lower(), 1.0)

    exposure_multiplier = 1.3 if internet_exposed else 1.0

    # Accumulate incremental LEF from vulnerabilities
    additional_lef = 0.0
    for v in vulnerabilities:
        cvss = float(v.get("cvss_score") or 0.0)
        is_kev = bool(v.get("known_exploited") or v.get("is_kev") or False)

        vuln_factor = 0.0
        if is_kev:
            vuln_factor += 0.08  # Actively exploited in wild
        if cvss >= 9.0:
            vuln_factor += 0.05
        elif cvss >= 7.0:
            vuln_factor += 0.02
        elif cvss >= 4.0:
            vuln_factor += 0.01

        additional_lef += vuln_factor

    total_multiplier = crit_multiplier * exposure_multiplier
    # Apply multiplier to additional risk, but bound total LEF to [0.0, 0.99]
    adjusted_lef = min(0.99, max(0.01, baseline_lef + (additional_lef * total_multiplier * 0.5)))
    adjusted_lef = round(float(adjusted_lef), 4)

    # Adjust Loss Magnitude: critical/exposed assets with large asset values weight towards asset value
    base_lm = max(baseline_lm_mean, asset_value * 0.1) if asset_value > 0 else baseline_lm_mean
    adjusted_lm_mean = round(float(base_lm * crit_multiplier), 2)
    adjusted_lm_std = round(float(baseline_lm_std), 4)

    return adjusted_lef, adjusted_lm_mean, adjusted_lm_std


def should_trigger_refresh(
    event: dict[str, Any],
    threshold_rules: dict[str, Any] | None = None,
) -> tuple[bool, str]:
    """Determine whether an incoming security event warrants a risk refresh.

    Parameters
    ----------
    event : dict[str, Any]
        Event dictionary containing event_type, severity, entity_type, old_value, new_value, etc.
    threshold_rules : dict[str, Any] | None
        Optional rule override configurations.

    Returns
    -------
    tuple[bool, str]
        (should_refresh: bool, reason: str)
    """
    event_type = str(event.get("event_type", "")).strip().lower()
    severity = str(event.get("severity", "info")).strip().lower()
    entity_type = str(event.get("entity_type", "")).strip().lower()

    # Rule 1: Active KEV or Critical vulnerability discovered
    if event_type in ("active_kev_exploit", "active_kev_critical_exposure", "vulnerability_discovered"):
        if severity in ("critical", "high"):
            return True, f"New high-risk vulnerability detected ({event_type})"

    # Rule 2: CVSS score changed to High or Critical
    if event_type in ("vulnerability_cvss_updated", "cvss_increased"):
        try:
            new_val = float(event.get("new_value") or 0.0)
            if new_val >= 7.0:
                return True, f"Vulnerability CVSS increased to {new_val}"
        except (ValueError, TypeError):
            if severity in ("critical", "high"):
                return True, "Vulnerability CVSS severity increased"

    # Rule 3: Asset exposure or criticality changed
    if event_type in ("asset_exposure_changed", "asset_criticality_changed", "asset_created"):
        return True, f"Asset profile changed ({event_type})"

    # Rule 4: Critical incident or misconfiguration detected
    if severity == "critical" and entity_type in ("asset", "vulnerability"):
        return True, f"Critical security event detected on {entity_type}"

    # Default: routine or low severity event does not trigger refresh
    return False, "Event does not meet risk refresh threshold"


def evaluate_risk_change(
    previous_metrics: dict[str, float],
    updated_metrics: dict[str, float],
    tolerance: float = 0.001,
) -> dict[str, Any]:
    """Compare previous and updated risk metrics and calculate deltas.

    Parameters
    ----------
    previous_metrics : dict[str, float]
        Must contain 'eal', 'var_95', 'cvar_95'.
    updated_metrics : dict[str, float]
        Must contain 'eal', 'var_95', 'cvar_95'.
    tolerance : float
        Threshold ratio above which a metric change is marked significant.

    Returns
    -------
    dict[str, Any]
        Deltas, percentage changes, and significance assessment.
    """
    prev_eal = float(previous_metrics.get("eal", 0.0))
    upd_eal = float(updated_metrics.get("eal", 0.0))

    prev_var = float(previous_metrics.get("var_95", 0.0))
    upd_var = float(updated_metrics.get("var_95", 0.0))

    prev_cvar = float(previous_metrics.get("cvar_95", 0.0))
    upd_cvar = float(updated_metrics.get("cvar_95", 0.0))

    delta_eal = round(upd_eal - prev_eal, 2)
    delta_var_95 = round(upd_var - prev_var, 2)
    delta_cvar_95 = round(upd_cvar - prev_cvar, 2)

    pct_change_eal = round(((upd_eal - prev_eal) / prev_eal * 100.0), 2) if prev_eal > 0 else 0.0

    is_significant = (
        abs(delta_eal) > 0
        and (prev_eal == 0 or abs(delta_eal / prev_eal) >= tolerance)
    ) or (abs(delta_var_95) > 0 and (prev_var == 0 or abs(delta_var_95 / prev_var) >= tolerance))

    return {
        "previous_eal": prev_eal,
        "updated_eal": upd_eal,
        "delta_eal": delta_eal,
        "pct_change_eal": pct_change_eal,
        "previous_var_95": prev_var,
        "updated_var_95": upd_var,
        "delta_var_95": delta_var_95,
        "previous_cvar_95": prev_cvar,
        "updated_cvar_95": upd_cvar,
        "delta_cvar_95": delta_cvar_95,
        "is_significant_change": is_significant,
    }

