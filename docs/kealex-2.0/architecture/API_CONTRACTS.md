# API contracts â€” initial inventory

| Path | Methods | Owner | Observed behavior |
|---|---|---|---|
| /v1/lex/arquivos | POST | svc-arquivos | Multipart file; JWT; optional process_id validated by tenant; optional `Idempotency-Key` (1â€“128 safe ASCII chars) scoped to tenant/uploader; same key/request returns existing file, changed content/name/process returns 409; returns metadata, hash and opaque ID |
| /v1/lex/arquivos | GET | svc-arquivos | Owner-scoped list, optional process_id filter; audits access |
| /v1/lex/arquivos/{file_id} | GET, DELETE | svc-arquivos | Owner-scoped; download attachment; audits access/deletion; inaccessible file returns 404 |
| /v1/lex/documentos, /k1/lex/documentos | GET, POST | svc-documentos canonical in Hostinger/Traefik profiles; hubkealex fallback in base profile only for unregistered paths | Both service aliases now execute the same tenant/user/process-scoped CRUD handlers; service owner and runtime profile still require gateway validation |
| /v1/lex/documentos/{get,by-processo,update,delete}, /k1/lex/documentos/{get,by-processo,update,delete} | POST | svc-documentos | Same scoped handlers under both prefixes; public proxy behavior remains unverified |
| /k1/lex/documentos and compatibility subroutes | GET, POST | svc-documentos in Hostinger/base/prod static routes; central handlers remain compatibility fallbacks | Nginx and Traefik declarations route both prefixes directly in inspected profiles |
| /k1/lex/processos... and /v1/lex/processos... | GET/POST/PATCH/PUT/DELETE | svc-processos in default, Hostinger and production Compose profiles; central K1 fallback remains available if its higher-priority service route is absent | Frontend uses K1; V1 aliases share handlers in the service. |
| /k1/lex/prazos... and /v1/lex/prazos... | GET/POST/PATCH/PUT/DELETE | svc-prazos in default, Hostinger and production Compose profiles; central compatibility handlers remain available as fallback | V1 and K1 aliases share authorization and response behavior in the service. |
| /v1/lex/audiencias... and /k1/lex/audiencias...; `/audiencias/update`, `/audiencias/delete` | GET/POST | svc-audiencia in default, Hostinger, production and Nginx Compose profiles; central compatibility handlers remain available as fallback | Same camelCase payload/response contract, JWT and active-tenant checks, lawyer row/process scope; update and delete remain POST operations. Frontend uses V1. |
| /v1/lex/intimacoes... and /k1/lex/intimacoes... | GET/POST/PATCH/DELETE | svc-intimacoes in default, Hostinger, production and Nginx Compose profiles; central compatibility handlers remain available as fallback | Same camelCase payload/response contract, JWT and active-tenant checks, and lawyer row/process scope on both aliases; frontend uses V1. |
| /k1/lex/financeiro... and /v1/lex/financeiro... | GET/POST/PATCH/PUT/DELETE | svc-financeiro in default, Hostinger and production Compose profiles; central compatibility handlers remain available as fallback | V1 and K1 aliases share authorization and response behavior in the service. |
| /v1/lex/contratos... | GET, POST | svc-contratos | V1-only service route; apply `svc-contratos/migrations/20261130_criar_tabelas_contratos.sql` through the reviewed migration process before runtime use. |
| /v1/lex/clientes... and /k1/lex/clientes... | GET/POST | svc-clientes | Compatibility aliases exist |
| /k1/lex/kea-store/carteira, /pacotes, /recargas, /recargas/{id} | GET/POST | svc-credit in default Compose; central API no longer registers these HTTP routes | JWT and active-tenant checks; recharge POST retains `Idempotency-Key`; shared schema/migration unchanged. Hub webhook and certificate credit operations remain internal legacy consumers. |

Not a complete OpenAPI or consumer inventory. File API now has owner-scoped listing and process association at upload. DocumentosPage now uploads bytes to svc-arquivos, then creates the legacy documentos metadata record with /v1/lex/arquivos/{id}; download uses authenticated Axios and legacy external URLs remain supported. End-to-end validation against a deployed route is pending. Complete gateway route, auth and consumer mapping in R0 before adding endpoints.

The partial generated OpenAPI snapshot is in `../evidence/R0-openapi-inventory.md`: it currently covers 12/14 microservices and is not a substitute for the frontend-consumer/gateway compatibility matrix.

The frontend consumer comparison is in `../evidence/R0-frontend-api-crosswalk.md`. The current TypeScript AST parser (`node scripts/audit-frontend-api.mjs`) found 175 source API call sites, 176 route variants and 170 unique method/path pairs with no unresolved paths. The frontend route list was compared with service declarations and central routes; two Hostinger destination mismatches for subscription handlers remain. The frontend directs password-reset requests to support; a secure reset flow remains a product/security design item. The billing-profile update mismatch was corrected from PUT to PATCH in `src/api/assinatura.ts`. Password recovery is not implemented in backend source; its identity verification, token lifecycle, delivery, abuse controls and generic response need a reviewed design before implementation.

## Gateway ownership inventory - static configuration only (2026-11-26)

The Nginx gateway config (`api-gateway/nginx.conf`) declares these route owners:

| Prefixes | Configured upstream | Notes |
|---|---|---|
| `/v1/lex/clientes`, `/k1/lex/clientes` | `svc-clientes` | Aliases; route must exist in deployed Compose network |
| `/k1/lex/processos`, `/v1/lex/processos` | `svc-processos` | Default and production Traefik plus Hostinger Nginx route both prefixes to the service; V1 aliases share handlers. The central API remains a K1 compatibility fallback. |
| `/v1/lex/audiencias`, `/k1/lex/audiencias` | `svc-audiencia` | Both aliases route to the service; legacy POST `/update` and `/delete` subroutes are preserved. |
| `/v1/lex/intimacoes`, `/k1/lex/intimacoes` | `svc-intimacoes` | Both aliases are configured in Nginx and Traefik Compose profiles; active public routing still requires runtime confirmation. |
| `/api/v1/escavador`, `/api/v1/certidoes` | `svc-integracoes` | External provider paths |
| `/v1/lex/arquivos` | `svc-arquivos` | 100 MiB body limit in this location |
| `/k1/lex/configuracoes`, `/k1/lex/agentes`, `/k1/lex/ia` | `svc-configuracoes` | AI/config endpoints |
| `/v1/lex/escritorios` | `svc-escritorios` | |
| `/v1/lex/usuarios`, `/k1/lex/usuarios` | `svc-usuarios` | Both Nginx locations target the Hostinger Compose service key |
| `/k1/lex/activities`, `/v1/lex/activities`, `/api/activities`, `/activities` | `svc-activities` | Four compatibility aliases |
| `/k1/lex/analise-documentos`, `/api/v1/integrations/google` | `svc-documentos` | Document analysis and Google integration |
| `/v1/lex/documentos*`, `/k1/lex/documentos*` | `svc-documentos` | Explicit Nginx routes now target the service; both aliases share scoped CRUD handlers |
| all remaining paths (`location /`) | `hubkealex` | Compatibility fallback only; explicit client, billing, document, finance and deadline locations take precedence. Validate each unmatched path against registered central routes |

Deployment variants remain profile-dependent. Billing, document CRUD, finance and deadline aliases are aligned statically on their domain services in Hostinger/production profiles; default Compose now also declares `svc-processos`, `svc-prazos` and `svc-financeiro`. Traefik-specific routers use priority 300 and the broad fallback priority 1; Nginx has explicit locations for both prefixes. Central finance/deadline handlers remain compatibility fallbacks. Static config does not prove the active profile or public upstream.

Treat the exact public route owner as unresolved until the chosen deployment profile is named and its effective routing is verified in an isolated environment. Do not change priorities or route contracts based only on this static inventory.

## Billing payer contract and profile differences (static, 2026-11-27)

- `POST /v1/lex/cobrancas/pagador`, `/k1/lex/cobrancas/pagador`, and `/cobrancas/pagador` require `cobrancaId`, payer name/email/CPF-CNPJ/postal code/address number and optional phone. The charge must belong to the signed tenant and remain open.
- The handler searches Asaas by normalized CPF/CNPJ before creating a payer and returns only `customerId`; it must never write tenant subscription billing/customer fields. Provider calls are mocked in unit tests.
- `docker-compose.yml` sends both `/v1` and `/k1` billing prefixes to `svc-cobrancas`, stripping either `/v1/lex` or `/k1/lex`.
- `docker-compose.prod.yml` routes both `/v1/lex/cobrancas` and `/k1/lex/cobrancas` to `kealex-svc-cobrancas` at priority 300; the Nginx gateway fallback is priority 1. Both strip prefixes to the direct-service aliases.
- `docker-compose.hostinger.yml` plus `api-gateway/nginx.conf` explicitly forwards `/v1` and `/k1` billing, documents, finance and deadline paths to their services; required services are declared in that profile.
- Unit tests check static routing declarations and FastAPI tests confirm aliases inside the service. Neither proves public proxy behavior. The active profile and effective route remain R0 blockers; do not deploy until isolated gateway verification passes.

## Domain route compatibility aliases (2026-11-27)

The following service handlers expose both `/v1` and `/k1` paths with the same authorization and response behavior:

| Service | Prefixes | Operations |
|---|---|---|
| `svc-documentos` | `/v1/lex/documentos`, `/k1/lex/documentos` | list, create, get, by-processo, update, delete |
| `svc-financeiro` | `/v1/lex/financeiro`, `/k1/lex/financeiro` | list, dashboard, get, create, update, delete |
| `svc-prazos` | `/v1/lex/prazos`, `/k1/lex/prazos` | list, get, vencendo, by-processo, create, update, delete |

In production Traefik preserves the complete URI for these routers. Hostinger Nginx forwards both prefixes to the corresponding service. Base Compose only declares the document service; finance and deadline requests remain on central compatibility handlers in that profile. These are static declarations plus isolated FastAPI/contract tests, not proof of deployed routing. Gate 0 still requires selection of the active profile and isolated gateway verification.

## Superseding Hostinger route inventory (2026-11-27)
The Hostinger Nginx/Compose static audit is recorded in `evidence/R0-inspection.md`. It supersedes the earlier statement that document CRUD falls through to the hub in that profile. Both document, finance, deadline and billing prefixes now route to their domain services; client and file upstream services are declared in the profile and included in gateway dependencies. The compatibility matrix remains open because the active deployment profile is unknown and no isolated gateway runtime check has been run.


## Frontend user-list route owner (2026-11-27)

`src/api/usuarios.ts` lists users at `/k1/lex/usuarios`; the canonical service now exposes this alias to the same tenant/office-scoped presenter as `/v1/lex/usuarios`. Base and production Traefik plus Hostinger Nginx route both list prefixes to `svc-usuarios`. Other user-management calls retain V1. Static contract tests cover route registration and gateway ownership; runtime routing is unverified.


## Process V1 alias update (2026-11-27)
`svc-processos` exposes V1 aliases for process CRUD, phase advance, client/party links and tracked-process APIs. Default and production Traefik, `docker-compose.traefik.yml`, and Hostinger Nginx route both process prefixes. The central API remains a K1 compatibility fallback. These are static declarations; the active server profile, image and host interpolation still require runtime confirmation.

### Document metadata retry contract
Both the canonical `svc-documentos` handler and the central compatibility fallback now derive `stored_file_id` from a validated private-file URL, scope reconciliation by tenant/uploader/process, and recover the winner after the shared unique constraint rejects a concurrent duplicate. Schema compatibility depends on the two unapplied migrations documented in `MIGRATION_PLAN.md`; do not activate this code against an unmigrated existing `documentos` table.
