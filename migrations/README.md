# Migration notes

## Safety boundary

These notes are not authorization to change a shared or production database. Never run a SQL migration or deployment from this document against a shared, staging-with-real-data, or production environment.

The legacy AI-provider migration is retained as a historical artifact: `add_provider_to_cfg_ia.sql`. Its former direct `mysql` command named an application database, and its rollback dropped a column without preserving data. Those instructions have been removed. Do not replay the migration or use the destructive rollback based on the historical notes.

## Kealex 2.0 migration workflow

For the document metadata migration, follow [`../docs/kealex-2.0/MIGRATION_PLAN.md`](../docs/kealex-2.0/MIGRATION_PLAN.md). That plan describes an isolated MySQL rehearsal and recovery evidence; the rehearsal has not been performed.

`run_sql_file.py` now refuses application `.env` fallback and accepts only a SQL file under this directory, a dedicated `KEALEX_ISOLATED_MIGRATION_DATABASE_URL`, an explicit `--confirm-isolated` flag, loopback MySQL, and a schema named for test/rehearsal/isolation. It also refuses to target the same database as `KEALEX_DATABASE_URL` when that variable is present. This guard is a local safety fence, not a substitute for reviewing the host, schema, snapshot and migration contents.

Example shape only; do not put credentials in shell history or commit them:

```powershell
# Populate this variable from a protected local secret source before running.
.\.venv312\Scripts\python.exe run_sql_file.py migrations/create_kealex_file_metadata.sql --confirm-isolated
Remove-Item Env:\KEALEX_ISOLATED_MIGRATION_DATABASE_URL
```

Do not execute that example until the disposable MySQL instance, synthetic data, temporary storage, pre-change snapshot and explicit test target have been verified. No migration is applied by this documentation change.

The document metadata retry uniqueness follow-up is `20261127_document_file_idempotency.sql`. If preflight shows the legacy `documentos.uploadado_por_id` column is absent, first use the conditional variant `20261127_document_uploader_scope.sql`. See preflight, rehearsal and rollback notes in `docs/kealex-2.0/MIGRATION_PLAN.md`. Neither migration has been applied.
