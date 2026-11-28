# Backend standards

Follow root AGENTS.md and service-local guidance. Use typed FastAPI schemas, explicit tenant/resource authorization, cohesive functions, transaction boundaries, timezone-aware timestamps, structured redacted logs and stable errors. Preserve route compatibility and pin service dependencies. Persisted behavior changes need migrations, rollback/recovery notes and isolated tests.
