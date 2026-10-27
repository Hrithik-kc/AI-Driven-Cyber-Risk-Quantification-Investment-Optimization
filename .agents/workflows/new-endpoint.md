# /new-endpoint
1. Read `docs/api-contract.md` and the matching spec in `docs/specs/`.
2. Add Pydantic schemas in `backend/app/schemas/`.
3. Put logic in a service (and `engine/` if it is calculation). Keep the route thin.
4. Add an API test in `backend/tests/api/`.
5. Add the client function in `frontend/src/lib/api/` and a type in `frontend/src/lib/types/`.
6. Update `docs/traceability-matrix.md`.
