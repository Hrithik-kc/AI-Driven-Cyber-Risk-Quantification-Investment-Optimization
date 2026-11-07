# Quantitative Risk & Financial Optimization Formulas

This document specifies the exact mathematical models and equations implemented across the Cyber Risk Quantification Platform engine.

---

## 1. Monte Carlo Annual Aggregate Loss Simulation

Implemented in `backend/app/engine/simulation.py`.

### Loss Event Frequency (LEF)
Modeled as a Poisson process where the number of loss events $N$ in a given year follows:
$$P(N = k) = \frac{\lambda^k e^{-\lambda}}{k!}$$
where $\lambda = \text{LEF} \in [0, 1]$.

### Loss Magnitude (LM)
Modeled as a continuous Lognormal distribution representing heavy-tailed financial damage per event:
$$\ln(L) \sim \mathcal{N}(\mu, \sigma^2)$$
where $\mu = \ln(\text{LM}_{\text{mean}}) - \frac{\sigma^2}{2}$.

### Annual Aggregate Loss
For each Monte Carlo iteration $j \in \{1, \dots, M\}$ (default $M = 10,000$):
$$\text{Annual Loss}_j = \sum_{k=1}^{N_j} L_{j,k}$$

### Risk Metrics
- **Expected Annual Loss (EAL)**:
  $$\text{EAL} = \frac{1}{M} \sum_{j=1}^M \text{Annual Loss}_j \approx \lambda \times \text{LM}_{\text{mean}}$$
- **Value at Risk ($\text{VaR}_{95}$)**:
  $$\text{VaR}_{95} = \text{Percentile}_{95}(\{\text{Annual Loss}_1, \dots, \text{Annual Loss}_M\})$$
- **Conditional Value at Risk ($\text{CVaR}_{95}$ / Expected Shortfall)**:
  $$\text{CVaR}_{95} = \mathbb{E}[\text{Annual Loss} \mid \text{Annual Loss} \ge \text{VaR}_{95}]$$

---

## 2. Control Portfolio Investment Optimization

Implemented in `backend/app/engine/optimizer/`.

### Decision Formulation
Let $x_i \in \{0, 1\}$ denote whether candidate control $i \in \{1, \dots, n\}$ is selected, $c_i \ge 0$ its annualized cost, and $B \ge 0$ the available budget.

- **Budget Constraint**:
  $$\sum_{i=1}^n c_i x_i \le B$$

- **Objective Function (Maximize EAL Reduction)**:
  $$\max \sum_{i=1}^n \Delta\text{EAL}_i \cdot x_i \quad \iff \quad \min \text{Residual EAL} = \text{Baseline EAL} - \sum_{i=1}^n \Delta\text{EAL}_i \cdot x_i$$

- **Relational Constraints**:
  - **Mandatory Controls**: $x_i = 1 \quad \forall i \in \text{Mandatory}$
  - **Excluded Controls**: $x_i = 0 \quad \forall i \in \text{Excluded}$
  - **Prerequisite Dependencies**: $x_{\text{child}} \le x_{\text{parent}} \quad \forall (\text{child requires parent})$

---

## 3. Return on Security Investment (ROSI)

Implemented in `backend/app/engine/roi.py`.

$$\text{ROSI} = \frac{\Delta\text{EAL} - \text{Annualized Control Cost}}{\text{Annualized Control Cost}} \times 100\%$$

### Boundary and Accounting Rules:
- If $\text{Annualized Control Cost} = 0$:
  - If $\Delta\text{EAL} > 0$, ROSI is reported as undefined / zero cost (infinitely cost-effective).
  - If $\Delta\text{EAL} = 0$, $\text{ROSI} = 0.0\%$.
- A positive ROSI indicates that the expected financial loss reduction exceeds the cost of implementing the security controls.

---

## 4. Operational Downtime and Business Impact

Implemented in `backend/app/engine/business_impact.py`.

$$\text{Gross Downtime Loss} = \text{Outage Duration (hours)} \times \text{Hourly Downtime Cost}$$

$$\text{Incremental Downtime Loss} = \begin{cases} 0 & \text{if already\_in\_loss\_magnitude is True} \\ \text{Gross Downtime Loss} & \text{otherwise} \end{cases}$$

$$\text{Total Incident Loss} = \text{Direct Loss} + \text{Incremental Downtime Loss}$$

---

## 5. Multi-Factor Remediation Priority Scoring

Implemented in `backend/app/engine/prioritization.py`.

$$P_{\text{base}} = 0.40 \times \left(\frac{\text{CVSS}}{10} \times 100\right) + 0.25 \times (\text{KEV} \times 100) + 0.20 \times (\text{Exposed} \times 100) + 0.15 \times (\text{Criticality} \times 100)$$

Priority tiers:
- **Critical** ($P \ge 80$): SLA 48 hours.
- **High** ($60 \le P < 80$): SLA 14 days.
- **Medium** ($40 \le P < 60$): SLA 30 days.
- **Low** ($P < 40$): SLA 90 days.

---

## 6. NIST CSF 2.0 Governance Coverage

Implemented in `backend/app/engine/governance/gap_analysis.py`.

$$\text{Coverage Rate} = \frac{\text{Mapped Subcategories}}{\text{Total Available Subcategories}} \times 100\%$$
