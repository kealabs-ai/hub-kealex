# R0 deployment entrypoint inventory (static)

Date: 2026-11-27
Scope: repository source only. No Jenkins state, Hostinger control panel, live container, deployment log, or public gateway was queried.

## Declared entrypoints

| Entrypoint | Compose selection in source | What this proves |
|---|---|---|
| `Jenkinsfile` | Copies and deploys `docker-compose.yml` in `/var/jenkins_home/apps/hubkealex` | The checked-in pipeline definition defaults to the base profile. It does not prove that a Jenkins job ran or that this is the current production stack. |
| `Jenkinsfile.alternative` | Deploys `docker-compose.yml` | A second pipeline definition also selects the base profile; job selection/execution is unknown. |
| `Jenkinsfile.with-install` | Runs Compose commands without an explicit `-f`, so Compose selects the default `docker-compose.yml` | The source defaults to the base profile; actual job use is unknown. |
| `deploy_manual.sh` / `.bat` | Runs Compose from the repository default, `docker-compose.yml` | Local/manual path selects the base profile; execution is unknown. |
| `deploy-hostinger.sh` / `.bat` | Starts with `docker-compose.hostinger.yml`; falls back to `docker-compose.yml` if the file is absent | A Hostinger-named path selects Hostinger when present, but the script does not establish that it has been used or remains authoritative. |
| `Jenkinsfile.groovy` | Runs `${composeCmd} down` and `${composeCmd} up` without `-f`, so Compose selects the default `docker-compose.yml` | This checked-in pipeline also defaults to the base profile; actual job use is unknown. |

## R0 conclusion

The repository contains multiple possible deployment paths. Checked-in pipeline definitions that were inspected mostly select the base Compose file; Hostinger-specific scripts select the Hostinger file. No source in this inventory identifies which job/script is currently configured or last executed for each environment. Static filenames and comments are not runtime evidence.

Therefore the active profile, effective public gateway, service image revisions, environment configuration, and database target remain unverified. Gate 0 stays open. Do not change gateway ownership based on this inventory, and do not run the deployment scripts as part of the migration work. No container, database, migration, provider, or deployment action was performed.

## Evidence inspected

- `Jenkinsfile`
- `Jenkinsfile.alternative`
- `Jenkinsfile.with-install`
- `Jenkinsfile.groovy`
- `deploy_manual.sh` / `deploy_manual.bat`
- `deploy-hostinger.sh` / `deploy-hostinger.bat`


## Local Compose profile crosswalk (static, 2026-11-27)

`docker-compose.local.yml` was omitted from the earlier five-profile route crosswalk. `docker compose --env-file .env.example -f docker-compose.local.yml config --quiet` returned success, and `config --services` lists 11 services. This validates Compose parsing/interpolation only; a blank secret placeholder/version-obsolete warning was emitted. `docker ps` could not connect to `npipe:////./pipe/docker_engine`, so no local container runtime was available.

The profile builds the shared `api-gateway/nginx.conf`, which has 13 distinct upstream names. In this Compose file, only `svc-integracoes` is declared as a network alias matching an upstream. Eight other upstream names (`svc-clientes`, `svc-processos`, `svc-documentos`, `svc-financeiro`, `svc-prazos`, `svc-usuarios`, `svc-configuracoes`, `svc-escritorios`) differ from the declared `kealex-svc-*` service keys and have no matching alias in the inspected file. Four targets (`svc-arquivos`, `svc-cobrancas`, `svc-activities`, `hubkealex`) have no corresponding service declaration. This is a static DNS/dependency mismatch, not a runtime failure observation.

No aliases/services/gateway rules were changed: the local profile's intended role and current use are unconfirmed. Add this profile to the full route/compatibility inventory before treating local Compose as an E2E environment. The Docker daemon remains unavailable; no container, DB, migration, provider, or deployment action occurred. Gate 0 remains open.

## Compose and migration-guard recheck (static, 2026-11-27)

- `docker compose --env-file .env.example -f ... config --quiet` passed for the six application variants: base, local, Hostinger, production, Nginx and Traefik.
- `docker compose --env-file .env.migration-test.example -f docker-compose.migration-test.yml --profile migration-rehearsal -p kealex-migration-rehearsal config --quiet` passed. This renders configuration only; it did not create/start the MySQL container.
- `.venv312\Scripts\python.exe -m unittest test_run_sql_file_safety -v` passed 9/9. The tests validate target filtering and reject unsafe/fallback invocation with mocked input; no DB connection or SQL execution occurred.
- Docker runtime remains unavailable (`docker ps` could not connect to the local engine). The local Compose upstream/alias mismatches remain static and unresolved; parsing success does not prove gateway startup. Gate 0 remains open.

### Local profile upstream count recomputation

The static comparison was recomputed from `docker compose ... config --format json` rather than raw YAML, then compared with the unique `proxy_pass http://...` hostnames in `api-gateway/nginx.conf`:

- 11 rendered Compose service keys; 13 distinct Nginx upstream hostnames.
- One exact upstream/network-alias match: `svc-integracoes`.
- Eight unresolved upstreams have a `kealex-svc-*` service/container name, but no exact upstream alias: `svc-clientes`, `svc-configuracoes`, `svc-documentos`, `svc-escritorios`, `svc-financeiro`, `svc-prazos`, `svc-processos`, `svc-usuarios`.
- Four upstreams have no corresponding service/container/alias: `hubkealex`, `svc-activities`, `svc-arquivos`, `svc-cobrancas`.

The calculation is configuration-only. Docker DNS, gateway startup and route response remain untested because the daemon is unavailable. No Compose changes were made.
