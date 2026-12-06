# svc-intimacoes knowledge

- The frontend hook is `kealex/src/hooks/useIntimacoes.ts`; intimation operations use V1, while audience operations in the same hook remain on K1.
- Existing central handlers are in `app/api/routes/resource_routes.py` and use the same shared table and authorization model.
- The existing table definition is `migrations/create_intimacoes.sql`. No service-owned migration is needed for this extraction.
- `processos` ownership columns used by the lawyer scope are `tenant_id`, `user_id`, and `advogado_id`.
- Gateways must route both `/v1/lex/intimacoes` and `/k1/lex/intimacoes` to this service without stripping/re-writing the URI. The service registers both aliases directly.
- Do not assume any Compose profile is active based on repository configuration alone.
