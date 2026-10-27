# /new-csv-schema
1. Define the schema in `backend/app/ingestion/schemas/<name>.py` (columns, types, ranges, keys).
2. Add a valid sample in `data/sample/` and tiny bad fixtures in `backend/tests/fixtures/`.
3. Add ingestion tests for valid, missing-column, duplicate and invalid-value cases.
4. Return row-level, actionable error messages.
