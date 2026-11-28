# R0 inspection evidence

Date 2026-11-25. Repositories inspected read-only before these planning files were added.

- Backend HEAD 15f032e, commit date 2026-11-25; initial git status was empty.
- Compose declares central API, identity/users/offices/clients, activities, billing, settings, documents, files, integrations, worker and RabbitMQ. Runtime state not queried.
- svc-arquivos/app/main.py: authenticated multipart upload, opaque UUID ID, tenant/user directory, download/delete; 100 MiB default; active tenant check queries MySQL.
- svc-arquivos/tests/test_tenant_isolation.py: cross-tenant download/delete denied and same-owner retrieval. Test does not override DB dependency; not run without isolated DB proof.
- svc-arquivos/README.md: private named volume and multi-host limitation; service not integrated with analysis upload.
- svc-documentos/app/api/routes/document_routes.py: separate metadata CRUD routes.
- api-gateway/nginx.conf and Compose labels route file bytes and document analysis to separate services.
- Frontend audit files 01, 07 and 12 reviewed; report simulated upload and recommend real storage vertical slice.
- No application, migration, runtime, DB or provider change; no test result claimed.

## R1 implementation follow-up
- Added metadata and audit models plus unapplied SQL migration for stored files and audit events.
- svc-arquivos persists upload metadata and SHA-256, validates PDF/DOC/DOCX signature prefixes, validates optional process association by tenant, lists owner-owned files, returns downloads as attachments and records success/denial audit events.
- Added tests for tenant/user scoping, process tenant association, inactive tenant denial, content mismatch cleanup, audit and delete behavior. Test fixture forces temporary SQLite and file storage.
- Test command attempted from svc-arquivos: ..\.venv\Scripts\python.exe -m unittest discover -s tests -v. Import failed because FastAPI is absent from backend virtualenv. Docker fallback is unavailable because no Docker daemon is running. Python AST syntax parse and git diff --check passed; tests remain unverified.
- No migration was run against a database. No deployment occurred.

## Additional R1 security review
- Removed the svc-arquivos-only shortcut that let role=admin skip active-tenant entitlement checks. Current owner already requires tenant and user claims; admin tokens now follow the same tenant status validation.
- Extended the inactive-tenant test to send role=admin, so this regression is covered by the isolated suite when dependencies are available.

## Activity logging privacy follow-up
- The activity middleware was already recording method, path and status without request/response bodies or query strings; the legacy local agent/knowledge docs were stale.
- svc-activities/app/main.py no longer prints database exception messages, which may include connection details. The log retains the exception type.
- Added tests/unit/test_logging_privacy.py for middleware body/query redaction and startup exception-message redaction. Test execution is still blocked by missing FastAPI in the available backend environment.

## Isolated test results follow-up
- svc-arquivos: 6/6 unittest cases passed on Python 3.12 with SQLAlchemy 2.0.30, using temporary SQLite and temporary file storage.
- svc-activities: 5/5 unit tests and 3/3 integration tests passed on Python 3.12 with SQLAlchemy 2.0.30; integration overrides DB access with in-memory SQLite.
- This verifies the pinned interpreter/dependency test profile. It does not exercise Docker orchestration or the MySQL migration.
- Docker daemon remains unavailable; the SQL migration remains unapplied and has not been rehearsed against isolated MySQL.

## Frontend document flow integration
- DocumentosPage no longer creates a fake CDN URL for uploaded files. It uploads multipart bytes to svc-arquivos with the selected process ID, then creates the existing documentos metadata record using the authenticated file path.
- If metadata creation fails, the frontend attempts to delete the just-uploaded file and reports when cleanup also fails.
- Downloads use the authenticated Axios client and saveAs; external legacy URLs remain supported.
- Deleting a document now fetches its metadata, deletes stored bytes when the URL points to svc-arquivos, then removes the legacy metadata record.
- Validation: npm.cmd run build passed (TypeScript build and Vite production build). Vite emitted the existing large-chunk warning; no frontend test suite is configured.

## Environment capability check — 2026-11-26
- Initial Python launcher invocation was inaccessible. A dedicated Python 3.12 virtual environment was later created with pinned service requirements; see isolated test results above.
- Docker CLI exists, but no Docker daemon pipe is available.
- No local mysqld/mysql executable, MySQL service, or KEALEX_DATABASE_URL environment variable was found.
- Therefore no isolated MySQL migration rehearsal was run. No configured application database was read or contacted.

## Frontend activity logging follow-up
- `kealex/src/api/activities.ts` no longer logs request parameters/payloads, response bodies or raw error objects. Error output includes only method, fixed route and HTTP status when available.
- Validation: static search of this API client and `npm.cmd run build` passed; Vite reports the existing large JavaScript chunk warning.
- JWT remains stored in `localStorage`; replacing it requires coordinated auth/backend/gateway cookie and CSRF design. Gate 1 remains open.

## Frontend logging security follow-up - 2026-11-26
- Static review of `kealex/src` found raw errors/details in activity, AI, process, deadline, finance, admin and document flows, plus raw render errors in ErrorBoundary.
- Error logging now emits fixed messages only; activity client may include HTTP status; shared logger discards error objects; ErrorBoundary no longer renders raw technical details.
- Static search and `npm.cmd run build` passed. Vite reports the main bundle is larger than 500 kB.
- JWT remains in localStorage. Cookie/CSRF migration needs coordinated authentication, gateway and backend design; it is not resolved here. Gate 1 remains open.

## XSS mitigation follow-up - 2026-11-26
- `kealex/src/components/MarkdownRenderer.tsx` now sanitizes generated Markdown HTML with DOMPurify and an explicit HTML tag/attribute allowlist. DOMPurify is declared as a direct frontend dependency.
- `npm.cmd ls dompurify --depth=0`, frontend production build, and `git diff --check` passed. The bundle-size warning remains.
- The frontend meta CSP still allows `unsafe-inline` and `unsafe-eval`; server headers, production/dev needs and JSON-LD nonce/hash strategy remain to be reviewed. This change does not close Gate 1.

## CSP hardening follow-up - 2026-11-26
- Removed `unsafe-eval` from the frontend meta CSP `script-src`; static search found no application `eval()`/`new Function()` calls.
- `unsafe-inline` remains; CSP is still a meta policy and needs server-header/nonced JSON-LD and browser validation. Gate 1 remains open.

## Backend log privacy follow-up - 2026-11-26
- Removed user email/tenant identifiers and webhook credential values from auth logs; startup and request handlers now avoid exception messages and tracebacks that could contain configuration or personal data.
- Billing/process/document integration logs now omit process/client/charge identifiers and provider response bodies; external-facing errors use generic messages. FiscalAPI unexpected errors log service name and exception type only.
- `/debug/db-status` now requires admin authorization and returns only a coarse connected/error state. Database startup failure logs exception type only and raises a generic initialization error.
- Manual diagnostic scripts no longer print response bodies, auth tokens, or process/client identifiers. The scripts were not executed because they may contact a running local API/database.
- `py_compile` passed for all changed Python files and `git diff --check` passed. Focused isolated unit tests are being run; no migration or deployment was performed.
- These changes reduce log exposure but do not resolve the auth/session, payment tokenization, malware/retention, gateway ownership, MySQL rehearsal, or browser E2E blockers. Gate 1 remains open.
- Isolated unit checks during this follow-up: svc-auth 5/5, svc-cobrancas schema 2/2, svc-processos phase query 1/1 and svc-clientes contracts 3/3 passed (11 total).
- svc-processos tracked-process unit suite could not initialize with an in-memory SQLite URL because its SQLAlchemy engine passes MySQL-only pool options; it was not run against a real DB. Integration suites and manual API scripts were not run.

## Billing authorization follow-up - 2026-11-26
- Static review found charge creation trusted `processoId` and `clienteId` from the request, without checking tenant membership or lawyer ownership.
- `svc-cobrancas` now authorizes staff roles for charge creation, scopes process and client lookups to the signed tenant, restricts lawyers to their own records, and requires the selected client to equal the process primary client. Missing/out-of-scope records return the same 404 response.
- Added SQLite in-memory tests that execute the real SQL queries for valid owner access, cross-tenant process/client, cross-user lawyer access, unrelated client/process, admin tenant scoping and client-role denial. `tests.unit.test_cobranca_schema`: 10/10 passed, including direct handler verification of the 403 response and rollback; changed Python files compile.
- No provider was called and no shared database was accessed. The checks cover charge creation only; other service authorization cases and gateway route behavior remain pending, so Gate 1 remains open.

## Document metadata authorization follow-up - 2026-11-26
- CRUD inspection found the legacy document metadata endpoints filtered by tenant only, while stored bytes were owner-only. This allowed same-tenant users to enumerate or alter another user's metadata and file path.
- `svc-documentos` list/get/by-processo/update/delete now also scope on `uploadado_por_id`. Creation is restricted to staff roles and validates the process tenant; lawyer tokens must own that process. The client role cannot create document metadata while the user-client association remains undefined.
- Added 9 SQLite in-memory tests covering owner-only list/get/update/delete, same-tenant lawyer isolation, cross-tenant process denial, role denial, authorized metadata creation and no insertion for another lawyer's process. `tests.unit.test_document_scope`: 9/9 passed; route/test compilation passed.
- Route paths and response fields remain unchanged. No database/provider service was contacted; no migration or deployment was performed. Office sharing and client access policies remain open, so Gate 1 remains in validation.
- Full svc-documentos unit discovery now passes 16/16 tests (9 ownership/scope plus document schema and mocked Google Drive client tests); Python compilation and git diff --check pass.

## Process diagnostics authorization follow-up - 2026-11-26
- Review found `/k1/lex/debug/todas-fases` returned phases from every tenant and all three aggregate diagnostics accepted any authenticated role. Diagnostic rows also included process identifiers in DEBUG logs.
- The three aggregate endpoints now require role `admin`; phase enumeration and counts join `fases` with `processos` and filter to the signed tenant. The per-process diagnostic continues to use the process owner/tenant scope. Diagnostic log output is static and excludes process IDs.
- Added isolated SQLite tests for admin-only access, tenant-specific phase/process results and diagnostic log redaction. `tests.unit.test_debug_authorization`: 3/3 passed; Python compilation passed.
- No shared database, deployment or migration was used. Gate 1 remains open because the broader route/auth matrix and effective gateway ownership are not yet verified.
- Full svc-processos unit discovery subsequently passed 8/8 on Python 3.12. A dummy MySQL URL was set only to initialize the module engine; all tests use pure functions or temporary SQLite, and no network/database connection was opened.

## Hostinger Nginx and Compose upstream audit (2026-11-27)

Static extractor compared every `proxy_pass` host in `api-gateway/nginx.conf` with service keys in `docker-compose.hostinger.yml`, then checked gateway `depends_on` coverage. The audit initially found undeclared `svc-clientes` and `svc-arquivos` upstreams and missing `svc-processos` gateway dependency. Hostinger Compose now declares `svc-clientes` and `svc-arquivos`, the gateway depends on all routed services, Nginx uses the Compose service key `svc-usuarios`, and `kealex-uploads` is declared as the private storage volume.

| Nginx paths | Upstream | URI behavior / evidence |
|---|---|---|
| `/v1/lex/clientes`, `/k1/lex/clientes` | `svc-clientes` | Full URI preserved; both aliases are registered by service |
| `/k1/lex/processos` | `svc-processos` | Full URI preserved; service registers K1 only |
| `/v1/lex/arquivos` | `svc-arquivos` | Full URI preserved; service registers V1 only |
| `/v1/lex/cobrancas`, `/k1/lex/cobrancas` | `svc-cobrancas` | Full URI preserved; service accepts these aliases |
| `/v1/lex/documentos`, `/k1/lex/documentos` | `svc-documentos` | Full URI preserved; both CRUD aliases registered |
| `/v1/lex/financeiro`, `/k1/lex/financeiro` | `svc-financeiro` | Full URI preserved; both aliases registered |
| `/v1/lex/prazos`, `/k1/lex/prazos` | `svc-prazos` | Full URI preserved; both aliases registered |
| all unmatched paths | `hubkealex` | Full URI preserved; fallback contract depends on central route registration |

Other direct locations are listed in `API_CONTRACTS.md`. The Hostinger upstream/dependency contract test and `docker compose ... config --quiet` pass statically. They do not start Nginx or verify DNS/network reachability.

Superseding route update (2026-11-27): `/v1/lex/processos` now has a Hostinger Nginx location and `svc-processos` V1 aliases for frontend-used process/fase/link/tracked-process APIs; production Traefik already matches that prefix. Base Compose still omits `svc-processos` and central fallback remains K1-only. The `svc-arquivos` migration is unapplied. `svc-clientes` startup invokes `Base.metadata.create_all`, and its qualification-field migration is not approved/applied here. Deploying this profile remains gated on isolated schema rehearsal, migration sequencing, profile selection and isolated gateway runtime checks. No application database, migration or deployment was used.


## Frontend user-list route owner (2026-11-27)
Frontend `src/api/usuarios.ts` lists users at `/k1/lex/usuarios`, while the canonical `svc-usuarios` handler previously exposed only `/v1/lex/usuarios`; the central fallback returned a reduced compatibility payload. The service now registers K1 as an alias to the same scoped list handler. Base/production Traefik rules and Hostinger Nginx route both list prefixes to `svc-usuarios`. The FastAPI route contract test and gateway static test cover the alias. Other user CRUD operations retain V1. No database or runtime gateway was used.


## Process V1 alias validation (2026-11-27)
Added V1 aliases to the existing process CRUD, phase, client/party link and tracked-process handlers. The Hostinger Nginx V1 prefix targets `svc-processos`; production Traefik already matches V1/K1. Service tests assert both paths and matching HTTP 201 for process/party creation. Python 3.12 svc-processos tests passed 11/11, gateway contract tests 4/4, Compose static parsing passed for four variants, and `git diff --check` passed. Base Compose still omits the service and central fallback still lacks V1 process routes. No MySQL, provider, container or migration was used.
