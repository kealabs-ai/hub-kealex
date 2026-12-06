# svc-audiencia knowledge

- Frontend hooks are in `kealex/src/hooks/useIntimacoes.ts`; hearing operations use V1, while intimation operations are separate.
- Existing central handlers and schemas are in `app/api/routes/resource_routes.py` and `app/api/schemas/schemas.py`.
- Existing table definition is `migrations/create_audiencias.sql`; no schema migration is part of this service extraction.
- Lawyer ownership uses `processos.tenant_id`, `processos.user_id`, and `processos.advogado_id`.
- Both `/v1/lex/audiencias` and `/k1/lex/audiencias` must reach the service unchanged; `/update` and `/delete` are POST suffix routes.
- Do not assume a checked-in Compose profile is active in a deployed environment.
