# Modeling Assumptions & Data Taxonomy

This document outlines the operational and statistical assumptions underlying the calculations.

---

## 1. Statistical Independence & Loss Distribution Assumptions
- **Frequency Distribution**: Loss events occur according to a stationary Poisson process within any given one-year modeling horizon.
- **Severity Independence**: Individual loss event magnitudes are statistically independent of the event frequency count.
- **Log-Normality**: Direct financial impacts exhibit heavy right-skewed distributions modeled via Lognormal distributions.

## 2. Control Portfolio & Mitigation Assumptions
- **Marginal Risk Reduction**: Individual control effectiveness values represent marginal reductions applied against relevant threat scenarios.
- **Independence & Compounding**: Multiple controls mitigating the same scenario compound non-linearly (multiplicative residual risk).
- **Process Maturity vs Effectiveness Separation**: CMMI/NIST maturity levels (1 to 5) describe process implementation quality and are strictly distinct from numeric risk reduction percentages.

## 3. Data Provenance & Labeling Taxonomy
All data ingested and processed carries explicit data labeling:
- `observed`: Telemetry collected directly from internal infrastructure (SIEM, EDR, CSPM, CMDB).
- `user_provided`: Parameters configured by internal stakeholders (financial loss magnitude bounds, budget).
- `synthetic`: Calibrated reference values or sandbox test fixtures (clearly flagged).
