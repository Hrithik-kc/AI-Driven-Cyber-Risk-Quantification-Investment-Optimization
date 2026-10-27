---
name: csv-ingestion
description: Use when adding or changing CSV import, validation, provenance or deduplication.
---
# CSV ingestion
Validate schema, types, ranges, required fields, duplicate keys, units, unknown references.
Keep the raw upload in `data/raw_uploads/`; store normalized records separately.
Record source name/type, import time, dataset hash/version and a data label per dataset.
Return row-level errors a non-developer can act on.
