# Release checklist

## R0
- [x] Baseline commit and initial Git status recorded
- [x] Audit and journey roadmap reviewed
- [x] Existing upload implementation and scope recorded
- [ ] Complete route/service/data ownership inventory (method/path declarations cover 14/14 apps; frontend crosswalk is `evidence/R0-frontend-api-crosswalk.md`; two subscription calls lack a matching handler at the statically selected Hostinger destination; details: `evidence/R0-gateway-route-crosswalk.md`; active profile/runtime, full authorization matrix and compatibility-writer review remain incomplete)
- [ ] Compatibility matrix reviewed (static per-profile route mapping exists; `docker-compose.nginx.yml` has four undeclared upstreams and incomplete TLS settings; effective profile/runtime and compatibility-writer review remain open)
- [x] Service tests use temporary SQLite identities/storage; no shared DB configured
- [ ] Pinned Python 3.12 test runtime operational (root and `svc-auth` `.venv312` directories exist, but both launchers point to a WindowsApps Python 3.12 executable that cannot create a process in this environment. The active Python 3.13 environment lacks dependencies including `bcrypt`, `prometheus_client`, `aiofiles` and `google-auth`; some focused checks passed only with process-local stubs. Offline dependency dry-run and selected tests do not establish the declared Python 3.12 runtime.)
- [ ] Isolated MySQL migration rehearsal
- [ ] Security/domain owner review (source-derived draft: `architecture/AUTHORIZATION_MATRIX.md`; not approved)
- [ ] First vertical acceptance criteria agreed (proposal: `architecture/FIRST_VERTICAL_SLICE_ACCEPTANCE.md`; product, security/privacy, legal, database and operations review pending)

## R1 document security
- [ ] Bytes and metadata persisted with recoverable failure behavior
- [ ] Link document to authorized resources without duplicate bytes
- [ ] Tenant/resource-scoped listing and download
- [ ] Validate safe name, size, MIME and signature; document malware policy (fail-closed ClamAV INSTREAM client and isolated protocol tests exist; private daemon provisioning, signature freshness/stream limits, quarantine/retention policy and security-owner approval remain open)
- [ ] Audit upload/link/list/access/download/delete/denial as policy requires, without content
- [ ] Retry/idempotency and failure cleanup covered
- [ ] Cross-tenant/user tests use isolated DB and temporary storage
- [x] Frontend upload/download now use svc-arquivos and preserve external URL support
- [ ] End-to-end validation against deployed route and coordinated migration
- [ ] No production deployment in this checklist
