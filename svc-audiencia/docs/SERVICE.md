# svc-audiencia

FastAPI service for hearing list, creation, update and deletion.

## Routes and contract

- `GET /v1/lex/audiencias` and `GET /k1/lex/audiencias`
- `POST /v1/lex/audiencias` and `POST /k1/lex/audiencias` (201)
- `POST /v1/lex/audiencias/update` and `POST /k1/lex/audiencias/update`
- `POST /v1/lex/audiencias/delete` and `POST /k1/lex/audiencias/delete`
- `GET /health`

Field names and response shape follow the existing `Audiencia` frontend type, including `tenantId`, `userId`, and `processoId` as an empty string when no process is linked. Update/delete remain POST operations to preserve the existing client contract.

## Authorization and database

Business routes require a valid HS256 bearer JWT, an internal staff role, and the existing active-tenant checks. Reads/writes are tenant-scoped. Lawyer users see their own hearings and hearings linked to processes where both `advogado_id` and `user_id` match their JWT subject. Linked processes must belong to the same tenant and pass the same lawyer ownership check.

The service maps existing shared table `audiencias` and reads `processos`. It does not create tables or include a migration. Central routes remain compatibility fallback. Configuration uses `KEALEX_SECRET_KEY`/`KEALEX_JWT_SECRET` and `KEALEX_DB_*` or `KEALEX_DATABASE_URL`. `KEALEX_CORS_ALLOWED_ORIGINS` accepts explicit comma-separated origins; wildcard is forbidden. Health is process liveness only. SQL errors log only exception type and sanitized driver metadata; clients receive a generic 503.
