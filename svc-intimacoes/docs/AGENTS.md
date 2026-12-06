# svc-intimacoes agent guidance

- Keep API field names, statuses, and response shape aligned with the existing `IntimacaoIn`/`IntimacaoUpdateIn` contract and frontend types.
- Preserve JWT validation, active-tenant checks, staff role restrictions, and lawyer row/process ownership filters on every operation.
- Use the existing shared `intimacoes` and `processos` tables. Do not call `Base.metadata.create_all()` or change schema without an explicit reviewed migration.
- Do not log bearer tokens, request bodies, SQL text, database URLs, or personal data. Keep database failures sanitized.
- Audience operations remain owned by the central API; do not move their calls with the intimation routes.
- Update `SERVICE.md`, `knowledge.md`, the architecture catalog, and API contract when route ownership or behavior changes.
