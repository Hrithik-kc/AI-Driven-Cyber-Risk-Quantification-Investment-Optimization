---
name: optimizer-constraints
description: Use when working on the budget-constrained control optimizer.
---
# Optimizer
Binary variable per control. Constraint: total cost <= budget, plus required, excluded and dependency rules.
Objective: minimize modeled residual risk (or maximize loss reduction). Model overlaps or disclose the simplification.
If infeasible, return status + reason. Never silently relax constraints.
