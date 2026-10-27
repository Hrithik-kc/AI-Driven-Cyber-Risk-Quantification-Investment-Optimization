# Architecture boundaries
Dependency direction: api -> services -> (engine, adapters, ingestion, db).
- `engine/` must NOT import fastapi, sqlalchemy, or anything from api/services/db.
- Route handlers contain no business logic: parse, call a service, return.
- All source joins use explicit IDs or documented matching rules. Never silently infer a match.
- Same seed + same data + same config = same result (reproducibility).
