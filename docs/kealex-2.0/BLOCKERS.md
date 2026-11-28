# Blockers and open questions

## Gate 0: deployment, owners and policy

- The active Compose profile, public gateway, deployed image revisions and database target are unknown. Static Jenkins/scripts disagree on profile selection; no live host/control-plane/container state was inspected.
- `svc-repositorios` exposes `/k1/lex/repositorios*`, but no frontend caller, central fallback, service declaration in inspected Compose files, or Nginx route was found. External profiles cannot be ruled out. Confirm service owner, reachability and consumers before routing or retiring it.
- The full role ? user ? tenant ? resource ? action matrix is a draft. Product, security/privacy and legal review remains open, including office/juridico/admin breadth, office sharing, forbidden/not-found behavior and audit requirements.
- The login `sub` to `clientes` identity link is not defined or verified. Client access to legal resources remains denied.

## Gate 1: isolated runtime and document security

- Docker Desktop's Linux engine is unavailable; isolated MySQL rehearsal, image builds and gateway/browser E2E have not run. No local MySQL service/client was found.
- Current follow-up directly invoked both root and `svc-auth` `.venv312` launchers; both fail with `Unable to create process` because they target the inaccessible WindowsApps Python 3.12 executable. The active Python 3.13 environment lacks `bcrypt`, `prometheus_client`, `aiofiles` and `google-auth`; focused tests that used process-local stubs are not equivalent to pinned-runtime validation. The release checklist now marks Python 3.12 unavailable rather than ready. Do not count the notice-route integration contract or full service suites as validated until a working pinned test runtime is available.
- `create_kealex_file_metadata.sql` and `add_asaas_checkout_to_tenants.sql` are authored but unapplied. Never use shared/production MySQL. The guarded migration executor passed its no-connection safety suite only.
- `svc-arquivos` and legacy `svc-repositorios` uploads fail closed on ClamAV verdicts in source. `KEALEX_CLAMD_HOST` is empty in the example environment; no daemon is provisioned or runtime-validated. Quarantine, retention, deletion, backup/restore, and office sharing need owner decisions.
- The legacy repository upload has opaque paths, bounded streaming (100 MiB default), SHA-256 and fail-closed ClamAV in source. Its owner/reachability are unresolved; `aiofiles` is declared but missing in the local venv, and tests substitute a writer. Real library/runtime is unverified.
- Document metadata links to authenticated stored bytes locally, but effective gateway routing, persistent storage behavior, migration rehearsal, and end-to-end browser flow remain unverified.

## Billing and external providers

- Trial access now fails closed when `trial_expires_at` is NULL across central and service guards. `migrations/20261127_trial_expiry_fail_closed.sql` is authored but unapplied; existing rows with NULL expiration may lose access until the bounded backfill is reviewed and rehearsed in disposable MySQL. Confirm seven-day semantics and affected-row counts with the billing/database owner before any rollout.
- Hosted Asaas checkout removes PAN/CVV from Kealex forms/source; migration, sandbox return/webhook verification, active billing owner and PCI review remain open. No live provider call was made.
- Escavador, DataJud, Google Drive and FiscalAPI tests use mocks/local protocol servers. Provider credentials, spend limits, consent, retention and live sandbox behavior remain unverified.

## R0 questions to resolve

1. Which service owns document metadata and which owns bytes, and which legacy writers remain supported?
2. Which resource types may link to one document, and can a file have multiple links?
3. Can an office member access another member's files, activities, deadlines and financial records?
4. Which accepted types/limits and ClamAV/quarantine/retention behavior are required? The code default for uploads is 100 MiB; operational compatibility with the daemon is unverified.
5. What retention, deletion, versioning, backup and restore rules apply?
6. Which isolated profile proves tests cannot target production, and who owns each route in that profile?

## Static gateway finding

Hostinger source maps `GET /k1/lex/auth/assinatura` and `POST /k1/lex/auth/assinatura/reativar` to the central catch-all, while those handlers are declared in `svc-auth` and absent from central routes. The frontend `forgot-password` API call was removed because no backend recovery flow exists; password reset needs a separate reviewed design. The active profile is not known; do not change routing based on this static finding alone. Details are in `evidence/R0-gateway-route-crosswalk.md`.

No shared database, migration, deployment, provider call, or Docker runtime was used. Gate 0 and Gate 1 remain open.

- Frontend Google Drive upload OAuth previously persisted the operator-supplied client secret in `sessionStorage`. It now holds the value only in page memory through popup completion and validates message origin/source. Browser E2E, deployed COOP/CSP behavior, broader XSS exposure, and JWT/session design remain unverified; do not count this as closing Gate 1.
