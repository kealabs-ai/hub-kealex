# Docker and local validation

Use service Dockerfiles/Compose only after confirming profile and environment. Keep secrets out of images/logs. File tests use temporary storage, not kealex-uploads. Provide dedicated test database/container and test credentials before invoking tests constructing a SQLAlchemy engine. No production Compose, deployment or destructive DB command in R0. Named volumes are host-local; verify backup/restore and do not assume multi-host sharing.

## Database connectivity helper

`test-mysql.sh` is deliberately disabled while no isolated MySQL Compose/CI profile is verified. The previous version read `KEALEX_DATABASE_URL` from a running service container and could connect to a shared database. Do not re-enable it by simply restoring that behavior. A replacement must accept only a dedicated isolated database URL, validate the target before connecting, and be covered by a disposable integration test. Run the SQL migration rehearsal only through the guarded procedure in `MIGRATION_PLAN.md`.

## Disposable migration database profile

`docker-compose.migration-test.yml` defines a single MySQL 8.4 service under the explicit `migration-rehearsal` profile. It binds only to loopback and uses tmpfs instead of a persistent volume. `.env.migration-test.example` is not a secret; create ignored `.env.migration-test` with separate random test-only user/root passwords before starting any container. The profile's Compose configuration passed `docker compose config --quiet`; no container was started and no SQL was applied. See `docs/kealex-2.0/MIGRATION_PLAN.md` for the exact future rehearsal/cleanup commands and evidence gates.
