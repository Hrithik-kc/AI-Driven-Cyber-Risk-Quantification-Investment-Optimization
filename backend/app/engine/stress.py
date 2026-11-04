"""
Stress Testing Engine — Adverse condition simulations for cyber risk quantification.

PURE calculation logic. No FastAPI or SQLAlchemy imports allowed here.
Per PRD v2.1 (FR-27, Section 5.8):
- Evaluates how cyber risk changes under adverse conditions.
- Stresses underlying parameters (event frequency, control effectiveness, loss severity, control failures).
- Compares baseline and stressed EAL, VaR-95%, and CVaR-95%.
- Supports reproducible seeded Monte Carlo simulations.
"""

from __future__ import annotations

import copy
from typing import Any

import numpy as np

from backend.app.engine.math_engine import run_monte_carlo


# Standard scenario identifiers
SCENARIO_INCREASED_THREAT_FREQUENCY = "increased_threat_frequency"
SCENARIO_REDUCED_CONTROL_EFFECTIVENESS = "reduced_control_effectiveness"
SCENARIO_INCREASED_LOSS_SEVERITY = "increased_loss_severity"
SCENARIO_COMBINED_STRESS = "combined_stress"
SCENARIO_CONTROL_FAILURE = "control_failure"
SCENARIO_CUSTOM = "custom"

STANDARD_SCENARIO_TYPES = {
    SCENARIO_INCREASED_THREAT_FREQUENCY,
    SCENARIO_REDUCED_CONTROL_EFFECTIVENESS,
    SCENARIO_INCREASED_LOSS_SEVERITY,
    SCENARIO_COMBINED_STRESS,
    SCENARIO_CONTROL_FAILURE,
    SCENARIO_CUSTOM,
}

# Standard scenario defaults per PRD & FR-27
DEFAULT_FREQUENCY_MULTIPLIER = 2.0  # 2x event frequency
DEFAULT_EFFECTIVENESS_MULTIPLIER = 0.5  # 50% effectiveness reduction
DEFAULT_SEVERITY_MULTIPLIER = 1.5  # 1.5x loss severity


def calculate_metric_changes(
    baseline: dict[str, float],
    stressed: dict[str, float],
) -> tuple[dict[str, float], dict[str, float]]:
    """Calculate absolute and percentage changes between baseline and stressed risk metrics.

    Parameters
    ----------
    baseline : dict[str, float]
        Baseline metrics with keys 'eal', 'var_95', 'cvar_95'.
    stressed : dict[str, float]
        Stressed metrics with keys 'eal', 'var_95', 'cvar_95'.

    Returns
    -------
    tuple[dict, dict]
        (absolute_changes, percentage_changes) with keys 'delta_eal', 'delta_var_95',
        'delta_cvar_95' and 'pct_change_eal', 'pct_change_var_95', 'pct_change_cvar_95'.
    """
    b_eal = float(baseline.get("eal", 0.0))
    b_var = float(baseline.get("var_95", 0.0))
    b_cvar = float(baseline.get("cvar_95", 0.0))

    s_eal = float(stressed.get("eal", 0.0))
    s_var = float(stressed.get("var_95", 0.0))
    s_cvar = float(stressed.get("cvar_95", 0.0))

    abs_changes = {
        "delta_eal": round(s_eal - b_eal, 2),
        "delta_var_95": round(s_var - b_var, 2),
        "delta_cvar_95": round(s_cvar - b_cvar, 2),
    }

    pct_changes = {
        "pct_change_eal": round(((s_eal - b_eal) / b_eal) * 100.0, 2) if b_eal > 0.0 else 0.0,
        "pct_change_var_95": round(((s_var - b_var) / b_var) * 100.0, 2) if b_var > 0.0 else 0.0,
        "pct_change_cvar_95": round(((s_cvar - b_cvar) / b_cvar) * 100.0, 2) if b_cvar > 0.0 else 0.0,
    }

    return abs_changes, pct_changes


def apply_controls_to_risk(
    lef: float,
    lm_mean: float,
    controls: list[dict[str, Any]] | None,
) -> tuple[float, float]:
    """Calculate effective LEF and LM mean after applying active security controls.

    Controls mitigate risk by reducing frequency (e.g. WAF, MFA), severity
    (e.g. backups), or both. Multiple controls are combined with diminishing returns
    (independent failure model): residual_factor = product(1 - e_i).

    Parameters
    ----------
    lef : float
        Loss Event Frequency (0.0 to 1.0).
    lm_mean : float
        Mean loss magnitude ($).
    controls : list[dict] | None
        List of control dictionaries, each with 'effectiveness' (0.0 to 1.0)
        and optional 'target' ('frequency', 'severity', or 'both'). Default: 'frequency'.

    Returns
    -------
    tuple[float, float]
        (effective_lef, effective_lm_mean)
    """
    if not controls:
        return lef, lm_mean

    freq_residual_factor = 1.0
    sev_residual_factor = 1.0

    for c in controls:
        eff = float(c.get("effectiveness", 0.0))
        if eff <= 0.0:
            continue
        # Bound effectiveness between 0.0 and 1.0
        eff = min(1.0, max(0.0, eff))

        target = str(c.get("target", "frequency")).lower()
        if target == "severity":
            sev_residual_factor *= (1.0 - eff)
        elif target == "both":
            # Split effectiveness across both frequency and severity
            split_eff = 1.0 - np.sqrt(1.0 - eff)
            freq_residual_factor *= (1.0 - split_eff)
            sev_residual_factor *= (1.0 - split_eff)
        else:
            # Default target is frequency reduction (standard FAIR prevention control)
            freq_residual_factor *= (1.0 - eff)

    effective_lef = min(1.0, max(0.0, lef * freq_residual_factor))
    effective_lm = max(0.01, lm_mean * sev_residual_factor)

    return effective_lef, effective_lm


def build_stressed_parameters(
    baseline_lef: float,
    baseline_lm_mean: float,
    baseline_lm_std: float,
    controls: list[dict[str, Any]] | None,
    scenario_type: str,
    *,
    frequency_multiplier: float | None = None,
    effectiveness_multiplier: float | None = None,
    severity_multiplier: float | None = None,
    failed_control_ids: list[int | str] | None = None,
) -> tuple[float, float, float, list[dict[str, Any]], dict[str, Any], list[str]]:
    """Determine stressed model parameters for a given scenario type without mutating inputs.

    Parameters
    ----------
    baseline_lef : float
        Baseline Loss Event Frequency.
    baseline_lm_mean : float
        Baseline mean loss magnitude ($).
    baseline_lm_std : float
        Baseline lognormal sigma.
    controls : list[dict] | None
        Baseline control configurations.
    scenario_type : str
        One of the standard scenario types or 'custom'.
    frequency_multiplier : float, optional
        Custom frequency multiplier.
    effectiveness_multiplier : float, optional
        Custom effectiveness multiplier (0.0 to 1.0).
    severity_multiplier : float, optional
        Custom severity multiplier.
    failed_control_ids : list, optional
        IDs of controls that fail entirely.

    Returns
    -------
    tuple
        (stressed_lef, stressed_lm_mean, stressed_lm_std, stressed_controls, applied_params, warnings)
    """
    st = scenario_type.lower().strip()
    if st not in STANDARD_SCENARIO_TYPES:
        raise ValueError(
            f"Unsupported scenario type '{scenario_type}'. "
            f"Allowed types: {sorted(list(STANDARD_SCENARIO_TYPES))}"
        )

    warnings: list[str] = []
    stressed_controls = copy.deepcopy(controls or [])
    stressed_lef = float(baseline_lef)
    stressed_lm_mean = float(baseline_lm_mean)
    stressed_lm_std = float(baseline_lm_std)

    applied_params: dict[str, Any] = {
        "scenario_type": st,
    }

    # 1. Increased Threat Frequency
    if st == SCENARIO_INCREASED_THREAT_FREQUENCY:
        mult = frequency_multiplier if frequency_multiplier is not None else DEFAULT_FREQUENCY_MULTIPLIER
        if mult <= 0:
            raise ValueError(f"frequency_multiplier must be > 0; got {mult}")
        raw_lef = baseline_lef * mult
        stressed_lef = min(1.0, raw_lef)
        if raw_lef > 1.0:
            warnings.append(f"Stressed LEF exceeded 1.0 ({raw_lef:.3f}); clamped to maximum probability 1.0")
        applied_params["frequency_multiplier"] = mult
        applied_params["raw_stressed_lef"] = round(raw_lef, 4)
        applied_params["clamped_stressed_lef"] = round(stressed_lef, 4)

    # 2. Reduced Control Effectiveness
    elif st == SCENARIO_REDUCED_CONTROL_EFFECTIVENESS:
        mult = effectiveness_multiplier if effectiveness_multiplier is not None else DEFAULT_EFFECTIVENESS_MULTIPLIER
        if not (0.0 <= mult <= 1.0):
            raise ValueError(f"effectiveness_multiplier must be between 0.0 and 1.0; got {mult}")

        if not stressed_controls:
            warnings.append("No active controls present in baseline; reduced control effectiveness produced no change")
        else:
            for c in stressed_controls:
                orig_eff = float(c.get("effectiveness", 0.0))
                c["effectiveness"] = max(0.0, min(1.0, orig_eff * mult))

        applied_params["effectiveness_multiplier"] = mult
        applied_params["modified_controls_count"] = len(stressed_controls)

    # 3. Increased Loss Severity
    elif st == SCENARIO_INCREASED_LOSS_SEVERITY:
        mult = severity_multiplier if severity_multiplier is not None else DEFAULT_SEVERITY_MULTIPLIER
        if mult <= 0:
            raise ValueError(f"severity_multiplier must be > 0; got {mult}")
        stressed_lm_mean = baseline_lm_mean * mult
        applied_params["severity_multiplier"] = mult
        applied_params["stressed_lm_mean"] = round(stressed_lm_mean, 2)

    # 4. Combined Stress (Frequency + Control Degradation + Severity)
    elif st == SCENARIO_COMBINED_STRESS:
        f_mult = frequency_multiplier if frequency_multiplier is not None else DEFAULT_FREQUENCY_MULTIPLIER
        e_mult = effectiveness_multiplier if effectiveness_multiplier is not None else DEFAULT_EFFECTIVENESS_MULTIPLIER
        s_mult = severity_multiplier if severity_multiplier is not None else DEFAULT_SEVERITY_MULTIPLIER

        if f_mult <= 0:
            raise ValueError(f"frequency_multiplier must be > 0; got {f_mult}")
        if not (0.0 <= e_mult <= 1.0):
            raise ValueError(f"effectiveness_multiplier must be between 0.0 and 1.0; got {e_mult}")
        if s_mult <= 0:
            raise ValueError(f"severity_multiplier must be > 0; got {s_mult}")

        raw_lef = baseline_lef * f_mult
        stressed_lef = min(1.0, raw_lef)
        if raw_lef > 1.0:
            warnings.append(f"Combined stress LEF exceeded 1.0 ({raw_lef:.3f}); clamped to 1.0")

        stressed_lm_mean = baseline_lm_mean * s_mult

        if not stressed_controls:
            warnings.append("No active controls present in baseline for combined effectiveness reduction")
        else:
            for c in stressed_controls:
                orig_eff = float(c.get("effectiveness", 0.0))
                c["effectiveness"] = max(0.0, min(1.0, orig_eff * e_mult))

        applied_params["frequency_multiplier"] = f_mult
        applied_params["effectiveness_multiplier"] = e_mult
        applied_params["severity_multiplier"] = s_mult
        applied_params["clamped_stressed_lef"] = round(stressed_lef, 4)
        applied_params["stressed_lm_mean"] = round(stressed_lm_mean, 2)

    # 5. Control Failure
    elif st == SCENARIO_CONTROL_FAILURE:
        failed_ids = {str(fid) for fid in (failed_control_ids or [])}
        applied_params["requested_failed_control_ids"] = list(failed_ids)

        if not failed_ids:
            warnings.append("No failed_control_ids supplied for control failure scenario")
        elif not stressed_controls:
            warnings.append("No controls configured in baseline; control failure has no effect")
        else:
            found_ids = {str(c.get("id")) for c in stressed_controls}
            missing_ids = failed_ids - found_ids
            if missing_ids:
                warnings.append(f"Requested failed control IDs not found in candidate controls: {sorted(list(missing_ids))}")

            failed_count = 0
            for c in stressed_controls:
                if str(c.get("id")) in failed_ids:
                    c["effectiveness"] = 0.0
                    c["is_failed"] = True
                    failed_count += 1
            applied_params["actually_failed_controls_count"] = failed_count

    # 6. Custom Scenario
    elif st == SCENARIO_CUSTOM:
        f_mult = frequency_multiplier if frequency_multiplier is not None else 1.0
        e_mult = effectiveness_multiplier if effectiveness_multiplier is not None else 1.0
        s_mult = severity_multiplier if severity_multiplier is not None else 1.0

        if f_mult <= 0:
            raise ValueError(f"frequency_multiplier must be > 0; got {f_mult}")
        if not (0.0 <= e_mult <= 1.0):
            raise ValueError(f"effectiveness_multiplier must be between 0.0 and 1.0; got {e_mult}")
        if s_mult <= 0:
            raise ValueError(f"severity_multiplier must be > 0; got {s_mult}")

        raw_lef = baseline_lef * f_mult
        stressed_lef = min(1.0, raw_lef)
        if raw_lef > 1.0:
            warnings.append(f"Custom LEF exceeded 1.0 ({raw_lef:.3f}); clamped to 1.0")

        stressed_lm_mean = baseline_lm_mean * s_mult

        failed_ids = {str(fid) for fid in (failed_control_ids or [])}
        for c in stressed_controls:
            cid = str(c.get("id"))
            if cid in failed_ids:
                c["effectiveness"] = 0.0
                c["is_failed"] = True
            else:
                orig_eff = float(c.get("effectiveness", 0.0))
                c["effectiveness"] = max(0.0, min(1.0, orig_eff * e_mult))

        applied_params["frequency_multiplier"] = f_mult
        applied_params["effectiveness_multiplier"] = e_mult
        applied_params["severity_multiplier"] = s_mult
        applied_params["failed_control_ids"] = list(failed_ids)

    return stressed_lef, stressed_lm_mean, stressed_lm_std, stressed_controls, applied_params, warnings


def run_single_stress_scenario(
    baseline_lef: float,
    baseline_lm_mean: float,
    baseline_lm_std: float,
    controls: list[dict[str, Any]] | None,
    scenario_config: dict[str, Any],
    iterations: int = 10_000,
    seed: int | None = 42,
    baseline_simulation_result: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Execute a single stress scenario, running baseline and stressed simulations,
    and computing absolute and percentage metric changes.

    Parameters
    ----------
    baseline_lef : float
        Baseline Loss Event Frequency (0.0 to 1.0).
    baseline_lm_mean : float
        Baseline mean loss magnitude (> 0).
    baseline_lm_std : float
        Baseline lognormal sigma (>= 0).
    controls : list[dict] | None
        Active baseline security controls.
    scenario_config : dict
        Configuration including 'scenario_type' and optional multipliers/failed_control_ids.
    iterations : int, optional
        Monte Carlo iterations (default 10,000).
    seed : int | None, optional
        Reproducibility seed.
    baseline_simulation_result : dict, optional
        Cached baseline simulation result to avoid re-simulating baseline.

    Returns
    -------
    dict
        Structured scenario result including baseline_metrics, stressed_metrics,
        absolute_changes, percentage_changes, applied_parameters, and warnings.
    """
    scenario_type = scenario_config.get("scenario_type", SCENARIO_CUSTOM)
    name = scenario_config.get("name") or scenario_type.replace("_", " ").title()
    desc = scenario_config.get("description") or _default_scenario_description(scenario_type)

    # 1. Calculate effective baseline parameters after applying baseline controls
    eff_b_lef, eff_b_lm = apply_controls_to_risk(baseline_lef, baseline_lm_mean, controls)

    # 2. Derive stressed parameters
    (
        s_lef,
        s_lm_mean,
        s_lm_std,
        s_controls,
        applied_params,
        warnings,
    ) = build_stressed_parameters(
        baseline_lef=baseline_lef,
        baseline_lm_mean=baseline_lm_mean,
        baseline_lm_std=baseline_lm_std,
        controls=controls,
        scenario_type=scenario_type,
        frequency_multiplier=scenario_config.get("frequency_multiplier"),
        effectiveness_multiplier=scenario_config.get("effectiveness_multiplier"),
        severity_multiplier=scenario_config.get("severity_multiplier"),
        failed_control_ids=scenario_config.get("failed_control_ids"),
    )

    # Calculate effective stressed parameters after applying stressed controls
    eff_s_lef, eff_s_lm = apply_controls_to_risk(s_lef, s_lm_mean, s_controls)

    # 3. Run baseline simulation if not provided
    if baseline_simulation_result is None:
        b_sim = run_monte_carlo(
            lef=eff_b_lef,
            lm_mean=eff_b_lm,
            lm_std=baseline_lm_std,
            iterations=iterations,
            seed=seed,
        )
    else:
        b_sim = baseline_simulation_result

    # 4. Run stressed simulation with the same seed for fair comparison
    s_sim = run_monte_carlo(
        lef=eff_s_lef,
        lm_mean=eff_s_lm,
        lm_std=s_lm_std,
        iterations=iterations,
        seed=seed,
    )

    # 5. Calculate metric deltas
    b_metrics = {
        "eal": b_sim["eal"],
        "var_95": b_sim["var_95"],
        "cvar_95": b_sim["cvar_95"],
        "effective_lef": round(eff_b_lef, 4),
        "effective_lm_mean": round(eff_b_lm, 2),
    }

    s_metrics = {
        "eal": s_sim["eal"],
        "var_95": s_sim["var_95"],
        "cvar_95": s_sim["cvar_95"],
        "effective_lef": round(eff_s_lef, 4),
        "effective_lm_mean": round(eff_s_lm, 2),
    }

    abs_changes, pct_changes = calculate_metric_changes(b_metrics, s_metrics)

    return {
        "scenario_type": scenario_type,
        "name": name,
        "description": desc,
        "applied_parameters": applied_params,
        "stressed_metrics": s_metrics,
        "absolute_changes": abs_changes,
        "percentage_changes": pct_changes,
        "warnings": warnings,
    }


def run_stress_suite(
    baseline_lef: float,
    baseline_lm_mean: float,
    baseline_lm_std: float,
    controls: list[dict[str, Any]] | None = None,
    scenarios: list[dict[str, Any]] | None = None,
    iterations: int = 10_000,
    seed: int | None = 42,
) -> dict[str, Any]:
    """Execute a comprehensive stress testing suite.

    If scenarios is None or empty, runs all 5 default PRD scenarios:
    1. Increased Threat Frequency (2x)
    2. Reduced Control Effectiveness (50%)
    3. Increased Loss Severity (1.5x)
    4. Combined Stress (Frequency 2x + Effectiveness 50% + Severity 1.5x)
    5. Control Failure (fails all controls or first available)

    Parameters
    ----------
    baseline_lef : float
        Baseline Loss Event Frequency (0.0 to 1.0).
    baseline_lm_mean : float
        Baseline mean loss magnitude ($).
    baseline_lm_std : float
        Baseline lognormal sigma (>= 0).
    controls : list[dict], optional
        List of candidate or active controls.
    scenarios : list[dict], optional
        List of scenario configurations to execute.
    iterations : int, optional
        Simulation count (default 10,000).
    seed : int | None, optional
        Random seed for reproducibility.

    Returns
    -------
    dict
        Structured results with baseline_metrics, scenario results, and summary.
    """
    if not (0.0 <= baseline_lef <= 1.0):
        raise ValueError(f"baseline_lef must be in [0.0, 1.0]; got {baseline_lef}")
    if baseline_lm_mean <= 0:
        raise ValueError(f"baseline_lm_mean must be > 0; got {baseline_lm_mean}")
    if baseline_lm_std < 0:
        raise ValueError(f"baseline_lm_std must be >= 0; got {baseline_lm_std}")

    safe_controls = copy.deepcopy(controls or [])

    # If no scenarios provided, generate standard 5 PRD stress scenarios
    if not scenarios:
        scenarios = _build_default_scenarios(safe_controls)

    # 1. Run baseline simulation once
    eff_b_lef, eff_b_lm = apply_controls_to_risk(baseline_lef, baseline_lm_mean, safe_controls)
    baseline_sim = run_monte_carlo(
        lef=eff_b_lef,
        lm_mean=eff_b_lm,
        lm_std=baseline_lm_std,
        iterations=iterations,
        seed=seed,
    )

    baseline_metrics = {
        "eal": baseline_sim["eal"],
        "var_95": baseline_sim["var_95"],
        "cvar_95": baseline_sim["cvar_95"],
        "effective_lef": round(eff_b_lef, 4),
        "effective_lm_mean": round(eff_b_lm, 2),
        "nominal_lef": baseline_lef,
        "nominal_lm_mean": baseline_lm_mean,
        "iterations": iterations,
        "seed": seed,
    }

    scenario_results: list[dict[str, Any]] = []
    suite_warnings: list[str] = []

    for sc_cfg in scenarios:
        res = run_single_stress_scenario(
            baseline_lef=baseline_lef,
            baseline_lm_mean=baseline_lm_mean,
            baseline_lm_std=baseline_lm_std,
            controls=safe_controls,
            scenario_config=sc_cfg,
            iterations=iterations,
            seed=seed,
            baseline_simulation_result=baseline_sim,
        )
        scenario_results.append(res)
        if res.get("warnings"):
            suite_warnings.extend(res["warnings"])

    # 2. Build summary of stress impacts
    summary = _build_stress_summary(baseline_metrics, scenario_results)

    return {
        "baseline_metrics": baseline_metrics,
        "scenarios": scenario_results,
        "summary": summary,
        "warnings": list(dict.fromkeys(suite_warnings)),  # deduplicate preserving order
    }


def _default_scenario_description(scenario_type: str) -> str:
    """Return user-friendly descriptive text for standard stress scenarios."""
    descriptions = {
        SCENARIO_INCREASED_THREAT_FREQUENCY: (
            "Adverse surge in annual threat activity, doubling the cyber event frequency (2x baseline)."
        ),
        SCENARIO_REDUCED_CONTROL_EFFECTIVENESS: (
            "Degradation of security control efficacy by 50% due to configuration drift or evasive threats."
        ),
        SCENARIO_INCREASED_LOSS_SEVERITY: (
            "Higher impact incident conditions, increasing loss magnitude by 1.5x (50% increase)."
        ),
        SCENARIO_COMBINED_STRESS: (
            "Severe multi-factor crisis: doubled threat frequency (2x), 50% control degradation, "
            "and 1.5x higher loss severity."
        ),
        SCENARIO_CONTROL_FAILURE: (
            "Outage or bypass of designated critical security controls."
        ),
        SCENARIO_CUSTOM: "Custom parameterized stress conditions.",
    }
    return descriptions.get(scenario_type, "Stress testing condition.")


def _build_default_scenarios(controls: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Generate default scenario configurations when none are specified."""
    failed_ids: list[int | str] = []
    if controls:
        # Default failure scenario targets the first control or all controls
        failed_ids = [c["id"] for c in controls]

    return [
        {
            "scenario_type": SCENARIO_INCREASED_THREAT_FREQUENCY,
            "name": "Increased Threat Frequency",
            "frequency_multiplier": DEFAULT_FREQUENCY_MULTIPLIER,
        },
        {
            "scenario_type": SCENARIO_REDUCED_CONTROL_EFFECTIVENESS,
            "name": "Reduced Control Effectiveness",
            "effectiveness_multiplier": DEFAULT_EFFECTIVENESS_MULTIPLIER,
        },
        {
            "scenario_type": SCENARIO_INCREASED_LOSS_SEVERITY,
            "name": "Increased Loss Severity",
            "severity_multiplier": DEFAULT_SEVERITY_MULTIPLIER,
        },
        {
            "scenario_type": SCENARIO_COMBINED_STRESS,
            "name": "Combined Stress",
            "frequency_multiplier": DEFAULT_FREQUENCY_MULTIPLIER,
            "effectiveness_multiplier": DEFAULT_EFFECTIVENESS_MULTIPLIER,
            "severity_multiplier": DEFAULT_SEVERITY_MULTIPLIER,
        },
        {
            "scenario_type": SCENARIO_CONTROL_FAILURE,
            "name": "Critical Control Failure",
            "failed_control_ids": failed_ids,
        },
    ]


def _build_stress_summary(
    baseline_metrics: dict[str, Any],
    scenarios: list[dict[str, Any]],
) -> dict[str, Any]:
    """Summarize stress test outcomes, identifying worst-case exposure and maximum deltas."""
    if not scenarios:
        return {}

    b_eal = baseline_metrics["eal"]
    worst_case_scenario: dict[str, Any] | None = None
    max_eal_increase = -float("inf")
    max_cvar_increase = -float("inf")

    for s in scenarios:
        stressed = s.get("stressed_metrics", {})
        delta_eal = s.get("absolute_changes", {}).get("delta_eal", 0.0)
        delta_cvar = s.get("absolute_changes", {}).get("delta_cvar_95", 0.0)

        if delta_eal > max_eal_increase:
            max_eal_increase = delta_eal
            worst_case_scenario = {
                "scenario_type": s["scenario_type"],
                "name": s["name"],
                "stressed_eal": stressed.get("eal", 0.0),
                "delta_eal": delta_eal,
                "pct_change_eal": s.get("percentage_changes", {}).get("pct_change_eal", 0.0),
            }

        if delta_cvar > max_cvar_increase:
            max_cvar_increase = delta_cvar

    return {
        "baseline_eal": b_eal,
        "worst_case_scenario": worst_case_scenario,
        "max_eal_increase": round(max_eal_increase, 2) if max_eal_increase != -float("inf") else 0.0,
        "max_cvar_increase": round(max_cvar_increase, 2) if max_cvar_increase != -float("inf") else 0.0,
        "total_scenarios_evaluated": len(scenarios),
    }
