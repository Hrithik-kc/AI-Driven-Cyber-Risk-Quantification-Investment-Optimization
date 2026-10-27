# Testing standards
- Every function in `engine/` needs unit tests with hand-calculated expected values.
- Test edge cases: zero frequency, zero loss, zero cost, invalid probability, unit mismatch, extreme loss.
- Optimizer tests: zero, small, normal and infeasible budgets. Spend must never exceed budget.
- Ingestion tests: valid, malformed, empty, missing-column, duplicate, oversized, invalid-value files.
- Use fixed seeds for simulations. Keep fixtures tiny in `backend/tests/fixtures/`.
