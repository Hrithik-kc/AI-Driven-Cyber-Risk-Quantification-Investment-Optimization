---
name: risk-formulas
description: Use when implementing or testing EAL, VaR, CVaR, downtime loss, ROI or ROSI in backend/app/engine.
---
# Risk formulas
- EAL = LEF (events per year) x LM (loss per event). Money per year. Keep units consistent.
- VaR(alpha) = alpha-quantile of simulated annual loss. CVaR = mean of losses >= VaR.
- Simulation: Poisson frequency x severity distribution; always take a seed; report count, alpha, horizon.
- Downtime loss = outage_hours x cost_per_hour, only if not already inside loss magnitude.
- ROI = (annual loss reduction - annualized cost) / annualized cost x 100. Zero cost: return undefined + explain.
- Controls reduce frequency, severity, or both, ONLY on their mapped scenarios.
- Maturity is NOT effectiveness. Keep separate fields.
