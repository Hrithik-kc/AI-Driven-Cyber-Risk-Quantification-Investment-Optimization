# Security and uploads
- Accept CSV only. Reject executables and unsupported types. Enforce a size limit.
- Never ingest passwords, private keys or credentials. Reject columns that look like secrets.
- Use parameterized queries via SQLAlchemy. Secrets live in `.env` only, never committed.
- Use synthetic or anonymized demo data. Never write to production security settings.
