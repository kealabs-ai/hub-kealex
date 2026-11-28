# R0 gateway route crosswalk â€” 2026-11-27

## Scope and method

Static comparison of the frontend API crosswalk, `api-gateway/nginx.conf`, `docker-compose.hostinger.yml`, central API route declarations, and the generated service OpenAPI inventory. No containers, shared databases, provider APIs, or public endpoints were contacted.

The Hostinger Nginx configuration has explicit locations for domain prefixes, while `/k1/lex/auth/...` has no dedicated location and therefore reaches `location /`, which proxies to `hubkealex:8000`. The Hostinger Compose profile declares both `hubkealex` and `svc-auth`, but its gateway dependencies do not include `svc-auth`.

## Frontend call coverage recomputation

Parsed the 170 unique current method/path pairs from `R0-frontend-api-crosswalk.md`, applied Nginx longest-prefix location selection from `api-gateway/nginx.conf`, and compared fallback calls to `app.openapi()` from the central app. The central app was imported with synthetic environment values and OpenAPI generated without lifespan/startup; no DB or provider connection was made.

| Hostinger Nginx destination | Matched frontend calls |
|---|---:|
| `hubkealex` catch-all | 33 |
| `svc-configuracoes` | 39 |
| `svc-documentos` | 24 |
| `svc-processos` | 14 |
| `svc-usuarios` | 11 |
| `svc-cobrancas` | 9 |
| `svc-escritorios` | 8 |
| `svc-activities` | 8 |
| `svc-clientes` | 6 |
| `svc-financeiro` | 6 |
| `svc-arquivos` | 4 |
| `svc-integracoes` | 1 |
| `svc-prazos` | 7 |
| **Total** | **170** |

Of 33 current frontend method/path pairs sent to the central catch-all, 31 have a matching central handler and two do not (the subscription routes below). The current frontend AST scan found 170 unique method/path pairs with no unresolved path expressions. The Hostinger mapping remains static source evidence, not proof of the active deployment.

## Confirmed route-owner mismatches

| Frontend call | Declared handler | Hostinger Nginx destination | Central handler | Finding |
|---|---|---|---|---|
| `GET /k1/lex/auth/assinatura` | `svc-auth/app/api/routes/billing_routes.py:536` | `hubkealex:8000` (catch-all) | Not found in central route source | Route exists in the service inventory but is not sent to its owner by this gateway config; central fallback has no matching handler. |
| `POST /k1/lex/auth/assinatura/reativar` | `svc-auth/app/api/routes/billing_routes.py:494` | `hubkealex:8000` (catch-all) | Not found in central route source | Route exists in the service inventory but is not sent to its owner by this gateway config; central fallback has no matching handler. |

The corresponding frontend call sites are `src/api/assinatura.ts:159` and `src/api/assinatura.ts:162`; both are listed in the regenerated frontend crosswalk and declared in `svc-auth` source.

## Gate decision

This is a configuration-level mismatch, not proof of the effective deployed route. The active Compose profile and external proxy are still unknown. Do not alter gateway ownership or deploy a routing change until the profile and intended auth owner are confirmed. If Hostinger is the target, the decision must clarify whether these handlers should be exposed from `svc-auth` or deliberately reimplemented in the central API; then add a static route-owner contract and validate the chosen profile in isolation.

This finding does not close R0. No migration or deployment was performed.

## Separate `docker-compose.nginx.yml` profile

The profile's `nginx-gateway` build context previously pointed to nonexistent `./nginx`. It now points to `./api-gateway`, which contains the checked-in Dockerfile and Nginx config. The Nginx config references four upstreams not declared as services in this profile: `hubkealex`, `svc-activities`, `svc-arquivos`, and `svc-cobrancas`; none is listed as a gateway dependency either. The profile publishes port 443 and mounts `./nginx/certs`, but `api-gateway/nginx.conf` only listens on port 80 and contains no TLS certificate directives; the `nginx` directory is absent.

The build-context correction removes one deterministic path error. Do not add service definitions or invent TLS settings to this profile without confirming whether it is still supported and which service set/TLS termination it is meant to use. Compose configuration parsing passes, but the daemon is unavailable and no image build/runtime validation was possible.

## Reproducible frontend route extraction (2026-11-27)

`node scripts/audit-frontend-api.mjs` parses current frontend TypeScript without network or service access. It found 175 source API call sites, 176 route variants (the certificate download/view call expands to two literal paths), 170 unique method/path pairs, and zero unresolved paths. The five pairs omitted from the prior table are the GET/POST base activity routes, the Google Drive file list, and certificate document/download GETs. Service OpenAPI/source plus the central route declarations confirm handlers exist. In the Hostinger static map, activities and Google Drive paths route to their declared services; certificate paths fall through to the central app.
## R0 frontend route crosswalk recheck - 2026-11-27
Re-ran `node scripts/audit-frontend-api.mjs`: 175 source call sites, 176 route variants, 170 unique method/path pairs and zero unresolved paths. Comparing generated Markdown against `docs/kealex-2.0/evidence/R0-frontend-api-crosswalk.md` found exact parity for all 170 route rows. Re-inspected current Hostinger Nginx/Compose and auth route declarations: `GET /k1/lex/auth/assinatura` and `POST /k1/lex/auth/assinatura/reativar` still fall through to the central API, while declarations are in `svc-auth` and central handlers are absent. The active profile and canonical owner remain unknown, so no gateway route was changed. Docker has no running engine and WSL enumeration returned access denied; no live runtime/database was checked.
