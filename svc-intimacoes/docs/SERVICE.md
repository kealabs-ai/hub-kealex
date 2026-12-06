# svc-intimacoes

FastAPI service for listing, creating, updating, and deleting legal intimations.

## Routes

The service exposes equivalent V1 and K1 aliases:

- `GET /v1/lex/intimacoes` and `GET /k1/lex/intimacoes`
- `POST /v1/lex/intimacoes` and `POST /k1/lex/intimacoes` (201)
- `PATCH /v1/lex/intimacoes/{id}` and `PATCH /k1/lex/intimacoes/{id}`
- `DELETE /v1/lex/intimacoes/{id}` and `DELETE /k1/lex/intimacoes/{id}`
- `GET /health`

Payload and response fields are camelCase and follow the existing frontend `Intimacao` type. Status values are `nova`, `lida`, `respondida`, and `ignorada`. The list response is an array; deletion returns `{ "ok": true }`.

## Authorization and data

Every business route requires a valid HS256 bearer JWT, an internal staff role (`admin`, `escritorio`, `advogado`, or `juridico`), and the existing active-tenant rules. Reads, writes, updates, and deletes are tenant-scoped. Lawyer users additionally see their own intimations and intimations linked to processes for which both `advogado_id` and `user_id` match their JWT subject. A supplied process must belong to the same tenant; lawyer process assignment uses the same ownership condition.

The ORM maps the existing shared `intimacoes` table and reads the existing `processos` table for ownership validation. This service does not create tables or include a migration. The legacy central handlers remain available as compatibility routes. Audience endpoints continue to be served by the central API.

## Configuration and operation

Configure `KEALEX_SECRET_KEY` (or `KEALEX_JWT_SECRET`) and either `KEALEX_DB_HOST`, `KEALEX_DB_NAME`, `KEALEX_DB_USER`, optional `KEALEX_DB_PASSWORD`/`KEALEX_DB_PORT`, or `KEALEX_DATABASE_URL`. `KEALEX_CORS_ALLOWED_ORIGINS` is a comma-separated explicit origin list; wildcard origins are rejected. The health endpoint is process liveness only and does not verify database connectivity.

SQLAlchemy failures are logged with exception type and sanitized driver metadata only. Clients receive a generic 503 response. Select the deployment profile and verify its effective routes/schema in an isolated environment before rollout.
