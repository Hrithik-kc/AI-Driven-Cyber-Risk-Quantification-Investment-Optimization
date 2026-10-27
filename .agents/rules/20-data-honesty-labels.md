# Data honesty
Every record and result carries one label: observed | imported | user_assumption | synthetic | predicted.
Connector status is one of: live, imported, simulated, unavailable, error.
- Never show simulated records as live telemetry.
- A failed refresh must report failure and must not overwrite the last valid assessment.
- CVSS is not incident probability. A KEV match does not mean the org is compromised.
- Show a disclaimer: outputs are estimates requiring qualified review.
- No compliance-certification claims. Mappings use mapped / unmapped / evidence-missing / review-required.
