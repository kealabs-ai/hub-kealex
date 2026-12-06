# svc-audiencia agent guidance

- Preserve the legacy camelCase request/response fields and POST mutation routes.
- Enforce valid JWT, active tenant, staff role, tenant-scoped row access and lawyer process ownership on every operation.
- Use the existing `audiencias` and `processos` tables. Do not add `create_all()` or alter schema without a reviewed migration.
- Do not log tokens, request bodies, SQL, database URLs or personal data; sanitize database errors.
- Keep documentation and gateway/Compose ownership records aligned when routes change.
