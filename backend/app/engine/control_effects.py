"""
Control Effects Engine (FR-13 & PRD Section 5.7).

PURE calculation logic. No FastAPI or SQLAlchemy imports allowed here.
Calculates how security controls mitigate Loss Event Frequency (LEF),
Loss Magnitude (LM severity), or both across specific scenarios.
"""

from __future__ import annotations

from typing import Any, Literal


def calculate_mitigated_parameters(
    baseline_lef: float,
    baseline_lm: float,
    controls: list[dict[str, Any]],
    overlap_damping_factor: float = 0.85,
) -> dict[str, float]:
    """Calculate post-control residual LEF and LM.

    Each control can have an effectiveness assumption (0.0 to 1.0) and an
    effect_target ('frequency', 'severity', or 'both').
    Multiple controls targeting the same parameter apply diminishing marginal returns
    using the documented overlap damping formulation:
      combined_effectiveness = 1 - prod(1 - eff_i * damping^(i-1))
    """
    if not (0.0 <= baseline_lef <= 1.0):
        raise ValueError(f"baseline_lef must be between 0.0 and 1.0, got {baseline_lef}")
    if baseline_lm < 0.0:
        raise ValueError(f"baseline_lm must be non-negative, got {baseline_lm}")

    if not controls:
        return {
            "residual_lef": baseline_lef,
            "residual_lm": baseline_lm,
            "frequency_reduction_pct": 0.0,
            "severity_reduction_pct": 0.0,
        }

    freq_controls = []
    sev_controls = []

    for c in controls:
        eff = float(c.get("effectiveness", 0.0))
        target = c.get("effect_target", "both")
        if target in ("frequency", "both"):
            freq_controls.append(eff)
        if target in ("severity", "both"):
            sev_controls.append(eff)

    # Sort descending so most effective control applies first
    freq_controls.sort(reverse=True)
    sev_controls.sort(reverse=True)

    def _combine(effects: list[float]) -> float:
        remaining = 1.0
        for i, eff in enumerate(effects):
            eff_clamped = max(0.0, min(1.0, eff))
            factor = overlap_damping_factor ** i
            remaining *= (1.0 - eff_clamped * factor)
        return 1.0 - remaining

    freq_reduction = _combine(freq_controls) if freq_controls else 0.0
    sev_reduction = _combine(sev_controls) if sev_controls else 0.0

    residual_lef = round(baseline_lef * (1.0 - freq_reduction), 6)
    residual_lm = round(baseline_lm * (1.0 - sev_reduction), 2)

    return {
        "residual_lef": residual_lef,
        "residual_lm": residual_lm,
        "frequency_reduction_pct": round(freq_reduction * 100, 2),
        "severity_reduction_pct": round(sev_reduction * 100, 2),
    }
