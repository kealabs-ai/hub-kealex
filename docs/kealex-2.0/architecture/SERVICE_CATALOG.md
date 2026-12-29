# Service catalog (initial)

Compose declarations inspected 2026-11-25; runtime health and replica state were not queried. Catalog refreshed 2026-11-26 for R1 code changes.

| Service | Observed responsibility / notes |
|---|---|
| hubkealex | Central API and legacy domain use cases; broad fallback |
| kealex-svc-auth | Authentication; confirm token/route ownership |
| kealex-svc-usuarios | User identity/profile |
| kealex-svc-escritorios | Office/tenant administration; semantics to confirm |
| kealex-svc-clientes | Client CRUD/search; canonical existing registry |
| svc-processos | Canonical owner for process CRUD, phases, process-client/party links and tracked-process snapshots/history. Default, Hostinger and production Compose profiles declare it and route both K1/V1 process paths to it; the central API retains K1 compatibility handlers. Process V1 aliases are registered in the service. Shared tables remain modeled/written by the central API. |
| svc-financeiro | Canonical owner for honoraria lifecycle and dashboard. Default, Hostinger and production Compose profiles declare it and route both API prefixes here; central compatibility handlers remain available. The central API still declares writers for the shared `honorarios` table. |
| svc-prazos | Canonical owner for legal deadline lifecycle and due-window queries. Default, Hostinger and production Compose profiles declare it and route both API prefixes here; central compatibility handlers remain available. The central API still declares writers for the shared `prazos` table. |
| svc-audiencia | Canonical HTTP owner for hearing list/create/update/delete; exposes V1/K1 aliases and retains the legacy POST update/delete routes. Registered in default, Hostinger, production and Nginx Compose profiles. Uses existing `audiencias` and reads `processos` for lawyer ownership; no schema creation or migration. Central handlers remain compatibility fallback. |
| svc-intimacoes | Canonical HTTP owner for intimation list/create/update/delete on V1 and K1 aliases. Registered in default, Hostinger, production and Nginx Compose profiles. Uses the existing shared `intimacoes` table and reads `processos` for tenant/lawyer scope; no schema creation or migration is included. Central handlers remain compatibility fallback; audiences remain central. |
| svc-activities | Activities; middleware omits request/response bodies and startup errors log type only |
| svc-cobrancas | Canonical owner for billing and legal-charge payments; protect payment data; central billing handlers remain compatibility fallback |
| kealex-svc-configuracoes | Settings and AI policy/configuration |
| svc-documentos | Direct-service owner for document metadata CRUD, analysis and Google Drive; shares the `documentos` table. Hostinger Nginx and the inspected Traefik profiles now explicitly route both CRUD prefixes to `svc-documentos`; the central handlers remain compatibility fallbacks. Effective gateway owner is still profile-dependent until runtime verification. |
| svc-contratos | Contract drafts, signers, financial terms and audit/outbox API. Default Compose routes `/v1/lex/contratos` to the service; migration `20261130_criar_tabelas_contratos.sql` is authored and must be reviewed/applied before runtime use. |
| svc-calculadoras | Deterministic, parameterized deadline, monetary update/interest, fee and civil/labor rubric calculations. Default, Hostinger and production Compose profiles route V1/K1 calculator endpoints; migration `svc-calculadoras/migrations/20261130_criar_tabelas_calculadoras.sql` is authored and unapplied. Index values, holidays and substantive legal calculation criteria remain explicit, versioned inputs. |
| svc-credit | Canonical HTTP owner for `/k1/lex/kea-store/{carteira,pacotes,recargas}`. Default Compose routes this prefix to svc-credit. Uses shared KeaCredits wallet/transaction tables and the existing migration; Hub webhook and certificate reservation/refund still use the legacy use case pending internal-service integration. |
| svc-arquivos | Private bytes, tenant/user scoped upload/list/download/delete, metadata/hash and audit; SQL migration still unapplied |
| svc-repositorios | Legacy repository/CDN/Drive index and local upload API; declared in default Compose without a public gateway route. No frontend consumer or Nginx upstream was found; ownership/reachability remain unresolved. Its upload endpoint is distinct from canonical svc-arquivos and has fail-closed ClamAV validation in source; scanner/runtime remain unverified. |
| svc-integracoes | External integrations; mock paid providers in tests |
| svc-kea-rag | RAG retrieval owner for tenant document chunks and embeddings (`/k1/lex/rag` and `/v1/lex/rag`). MySQL holds the document record and scope; Weaviate (collection `KeaDocumentChunk`, multi-tenant, hybrid search) holds chunks and vectors. Declared in default Compose on the internal network only, without gateway route. Schema in `svc-kea-rag/migrations/20261215_criar_tabelas_rag.sql` is unapplied. Answer generation with an LLM is not implemented. |
| kealex-svc-auth-worker | Worker role; exact queue responsibility to verify |
| rabbitmq | Message broker |

Multiple deployment variants exist. `docker-compose.yml` declares `svc-processos`, `svc-prazos`, `svc-financeiro`, `svc-repositorios` and `svc-contratos`; `docker-compose.prod.yml` declares `svc-processos`, `svc-financeiro` and `svc-prazos` (plus files, auth, clients, billing and gateway). `docker-compose.hostinger.yml` and `docker-compose.nginx.yml` have different service sets. Compose declarations do not prove a profile is deployed. `svc-repositorios` gateway ownership remains unresolved. See architecture/API_CONTRACTS.md for route/upstream mapping and conflicts.

Canonical owner is a design designation, not proof of a single writer: the central API continues to register compatibility handlers against several service-owned shared tables. See [`OWNERSHIP_MATRIX.md`](OWNERSHIP_MATRIX.md) for the observed duplicate-writer map and remaining R0 decisions.

## Hostinger profile follow-up (static, 2026-11-27)
`api-gateway/nginx.conf` routes both `/v1` and `/k1` client paths to `svc-clientes`; Hostinger Compose now declares that service. It also declares `svc-arquivos` with the existing `kealex-uploads` named volume, satisfying the configured `/v1/lex/arquivos` Nginx upstream. Nginx upstream/dependency contract test and Compose static parsing pass. The client qualification and file metadata migrations remain unapplied; `svc-clientes` calls `Base.metadata.create_all` at startup, so migration/schema ordering and side effects need isolated review before deployment. This profile is not cleared for deployment.


## R0 ownership matrix
See [`OWNERSHIP_MATRIX.md`](OWNERSHIP_MATRIX.md) for the frontend route, service, shared-table and gateway-profile mapping, including duplicate central compatibility writers and unresolved gates.


## Legacy repository-service reachability (static, 2026-11-27)
The route inventory contains `/k1/lex/repositorios*` in `svc-repositorios`; static searches found no frontend call, matching route in the central fallback, or Nginx upstream/location. The default Compose file declares the service without public gateway routing. This does not prove the service is unreachable in an external profile. Do not add gateway routing or retire the endpoints until the active profile and owner are confirmed. Its local upload is separately hardened for path, size and hash, but ClamAV is fail-closed in source; daemon provisioning and runtime reachability remain unverified.
| svc-atendimento | Canonical owner for lawyer client-contact records (name, phone, scheduled time, description) on `/v1/lex/atendimentos` and `/k1/lex/atendimentos`. Owns table `atendimentos` via `svc-atendimento/migrations/create_atendimentos.sql`, which must be reviewed and applied before runtime use. Not yet wired to the frontend. |
