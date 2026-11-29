# Dependency map and compatibility matrix

| Component | Current evidence | Kealex 2.0 |
|---|---|---|
| Python | 3.12 slim in inspected Dockerfiles | Keep |
| FastAPI | 0.111.0 pinned in inspected services | Keep; upgrade only with compatibility evidence |
| SQLAlchemy | 2.0.30 pinned | Keep |
| MySQL | shared relational DB | Keep; inspect runtime/version/settings |
| Docker Compose | multiple deployment variants | Keep; add isolated test profile after review |
| Private file bytes | host-local named volume | Keep for single-host pilot only after backup/restore; multi-host needs storage decision |
| React/TypeScript | sibling frontend repo | Preserve |
| Redis/Celery/OpenTelemetry | not established in inspected baseline | Do not introduce in R0 |

svc-arquivos uses Python multipart, python-jose, SQLAlchemy and PyMySQL; svc-documentos includes Pydantic and document/PDF processing dependencies. Root requirements is not a complete per-service lock. MySQL is configured by KEALEX_DATABASE_URL or KEALEX_DB_*; no values were read. No live SBOM, vulnerability scan, or running image version check was performed.
