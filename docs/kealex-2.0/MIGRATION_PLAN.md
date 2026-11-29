# Migration plan

The document metadata and hosted-checkout tracking SQL migrations are prepared but were not applied. Validate them against isolated MySQL and plan backup/rollback before deployment.

## Candidate: fail-closed trial expiry
`migrations/20261127_trial_expiry_fail_closed.sql` backfills only trial rows with a missing `trial_expires_at`, using the existing `trial_started_at` or `created_at` plus seven days. All central/service access guards now deny trials with no expiration timestamp. Before rehearsal, confirm `tenants.trial_expires_at`, `trial_started_at`, `created_at` and `plano` exist and the seven-day policy is approved; if these columns are absent, stop and establish the historical migration order first. Rehearse this bounded update in disposable MySQL: snapshot, count affected rows, inspect null start/creation timestamps, verify expiry values against the seven-day policy, and restore the snapshot. Preserve a pre/post list of synthetic row IDs and dates; rollback restores those exact prior `trial_expires_at` values from the disposable snapshot rather than nulling all trial expirations. Do not apply until billing/data owners approve the effect on legacy tenants; never run against shared/production DB.

Keep shared MySQL compatibility. Version SQL changes; create_all() is not a migration tool. Prefer additive changes, bounded tenant-scoped backfills, count/ownership validation, rehearsal, recovery/rollback and only then reader/writer cutover. Avoid cross-service foreign keys until ownership and deployment coupling are agreed. Never rehearse on shared/production DB.

## Candidate: document metadata
Initial metadata is keyed by opaque file ID and stores tenant, uploader, size, detected media type, SHA-256, timestamps, deletion state, optional tenant-validated process ID and optional idempotency key. A unique key scoped to tenant/uploader makes retries return the original file; the same key with a different file or process is rejected. Requests without the header remain compatible. A generic multi-resource link relation remains future work. Bytes stay private. Initial SQL is migrations/create_kealex_file_metadata.sql. It is not applied; validate on isolated MySQL and plan backup/rollback before deployment.

## Candidate: LegalCase
Keep existing process identifiers and routes. Add internal case without CNJ and compatible process relation. Backfill must be deterministic, idempotent, tenant-scoped, counted and reversible; require domain review.

## Candidate: hosted Asaas checkout tracking
`migrations/add_asaas_checkout_to_tenants.sql` adds nullable `tenants.asaas_checkout_id` so an authenticated tenant can resume its existing recurring checkout. Both the central fallback and `svc-auth` ORM models now include the column. The migration remains unapplied. Add this migration to the same disposable MySQL rehearsal only after the database owner confirms the target schema and release order; verify both service model contracts, checkout event configuration, recovery from pending/expired sessions, and snapshot restoration. Do not apply to shared databases or deploy while gateway ownership and PCI review remain open.



## Isolated MySQL rehearsal playbook (not executed)

This procedure is preparation only. Do not point it at any shared, staging-with-real-data, or production database. No migration has been applied.

The disposable database definition is `docker-compose.migration-test.yml`. It contains only a MySQL 8.4 service, binds to `127.0.0.1`, stores its data in container tmpfs, and is isolated under a dedicated Compose project/profile. `.env.migration-test.example` is only a shape example; copy it to the ignored `.env.migration-test` and replace both placeholders with different random, test-only passwords before any start. The Compose file uses a supplied root password rather than MySQL's random-root mode so startup logs do not reveal the generated root credential. Never use the sample passwords, root `.env`, or production secrets. `docker compose config --quiet` was validated; the container has not been started.

After creating the private env file and reviewing its values, the isolated service commands are:

```powershell
docker compose --env-file .env.migration-test -f docker-compose.migration-test.yml -p kealex-migration-rehearsal --profile migration-rehearsal config --quiet
docker compose --env-file .env.migration-test -f docker-compose.migration-test.yml -p kealex-migration-rehearsal --profile migration-rehearsal up -d --wait mysql-migration-test
# After the rehearsal and evidence capture:
docker compose --env-file .env.migration-test -f docker-compose.migration-test.yml -p kealex-migration-rehearsal --profile migration-rehearsal down --volumes --remove-orphans
```

These commands are instructions for a future local isolated rehearsal. They were not executed in this turn.

### Preconditions

1. Start only the `mysql-migration-test` service with `--env-file .env.migration-test`, `-f docker-compose.migration-test.yml`, `-p kealex-migration-rehearsal` and `--profile migration-rehearsal`. Wait for health, then confirm the host is `127.0.0.1`, port matches the test file, schema is the test schema, and there are no other services in this project. Record MySQL version, `sql_mode`, charset and collation; redact credentials.
2. Do not load `.env`, `.env.prod`, Compose production secrets, or the normal application `KEALEX_DATABASE_URL`. Supply a dedicated test URL/credentials from a protected local file or secret store outside Git and shell history. Confirm the database name and host against an explicit test allowlist before connecting.
3. Pin the exact migration file(s) and SHA-256. For `create_kealex_file_metadata.sql`, confirm both target tables are absent. For `add_asaas_checkout_to_tenants.sql`, first obtain database-owner confirmation of the target schema and release order; then confirm `tenants` exists and both `asaas_checkout_id` and `idx_tenants_asaas_checkout_id` are absent. Stop on any existing target or drift: `CREATE TABLE IF NOT EXISTS` does not prove an existing definition matches, and the checkout `ALTER TABLE` is not idempotent.
4. Take a disposable pre-change snapshot and verify it can be read. The rehearsal database must contain no real legal/client records.

### Apply and verify

1. Use the guarded `run_sql_file.py` executor with `KEALEX_ISOLATED_MIGRATION_DATABASE_URL` from a protected source and the explicit `--confirm-isolated` flag. It accepts only loopback MySQL/test schemas and refuses `.env` fallback. Execute `migrations/create_kealex_file_metadata.sql` exactly once. Execute `migrations/add_asaas_checkout_to_tenants.sql` only after the owner/order precondition above is documented, and exactly once. Capture each exit status and migration checksum, never the credential or full connection string. MySQL DDL can partially commit; after any error, stop and inspect the disposable schema before retrying.
2. Query `information_schema.tables`, `columns` and `statistics` to verify both file tables are InnoDB/utf8mb4 and contain the exact columns, nullability, lengths, primary keys and indexes declared in the migration. Explicitly confirm `DATETIME(6)` precision and that the intentional absence of cross-service foreign keys remains true. For checkout, verify `tenants.asaas_checkout_id` is nullable `VARCHAR(80)` and `idx_tenants_asaas_checkout_id` contains only that column. Compare both migrations against the pre-change snapshot and ORM contracts.
3. Start only the document/file services needed for the test with the dedicated MySQL URL and a temporary storage directory. Use a synthetic token and a synthetic process belonging to the same tenant/uploader.
4. Exercise upload, metadata creation, owner-scoped listing/download, audit event creation, tombstone/delete and retry/failure cleanup. Include same-key/same-content replay, same-key/different-content conflict, owner scoping, another tenant, mismatched process, absent metadata table and a simulated metadata-write failure after bytes are written. Verify counts and SHA-256 on both sides; a failed upload must leave neither a success metadata row nor untracked test bytes.
5. Save sanitized command results, schema inspection, test output, table counts and storage cleanup evidence. Do not save tokens, file contents, credentials or real PII.

### Rollback rehearsal

1. Stop the test services and verify no test process is connected. Confirm the rehearsal uses only synthetic records and temporary storage.
2. Remove the temporary test bytes. In this disposable instance, reverse the checkout DDL (`DROP INDEX idx_tenants_asaas_checkout_id ON tenants`, then `ALTER TABLE tenants DROP COLUMN asaas_checkout_id`) only if that migration was included. Drop `kealex_file_audit_events` and `kealex_stored_files` only in this disposable instance. Restore the pre-change snapshot and verify the file tables and checkout column/index are absent and the database is otherwise unchanged.
3. Record elapsed recovery time and any orphan bytes/rows. If cleanup or restoration fails, discard the entire disposable instance; do not improvise a cleanup against another environment.

### Release rollback constraint

The disposable rollback above is not a production rollback plan. If a future approved rollout writes real rows, rollback must first stop new writes and return readers to the compatible legacy path while preserving the new metadata, audit rows and private bytes for reconciliation. Never drop these tables or delete bytes as a production rollback shortcut. A production backup/restore, retention and data-reconciliation plan still requires database/security owner review and a separate approved rehearsal.

### Exit evidence

This migration gate is complete only when the isolated rehearsal, failure cleanup, counts/hash reconciliation, and snapshot restoration all pass and a database owner reviews the evidence. Static SQL review or SQLite tests alone do not satisfy this gate.

## Asaas checkout static contract check
`svc-auth/tests/unit/test_billing_migration_contract.py` verifies the `asaas_checkout_id` migration declaration/index against the auth and central fallback models without connecting to a database. It passed with the existing hosted-checkout tests (6/6, Python 3.12). This does not replace the required disposable MySQL rehearsal or database-owner approval; do not apply this migration to shared environments.

## Migration executor guard validation
`test_run_sql_file_safety.py` passed 9/9 on the installed global Python 3.12 runner. It verifies loopback and isolated-schema restrictions, rejection of remote/shared targets and application-URL collisions, migration-path allowlisting, SQL splitting, and no `.env`/`KEALEX_DATABASE_URL` fallback. This does not connect to MySQL or prove the schema migration/rollback; the disposable rehearsal is still required.

The disposable rehearsal procedure now includes the checkout migration's non-idempotent preflight, owner/order prerequisite, exact column/index verification, and disposable rollback. This is procedural documentation only; the migration remains unapplied. Rehearse it only in the disposable MySQL profile after the database owner confirms the target schema and release order.

## Document metadata retry uniqueness (authored, unapplied)

`migrations/20261127_document_file_idempotency.sql` adds a nullable `documentos.stored_file_id`, backfills canonical private-file URLs, then creates a unique scope index on tenant/uploader/process/file. The ORM and handler use this field to make concurrent duplicate creates converge on the committed metadata row. Legacy or external URLs remain `NULL` and are outside this constraint.

Before applying these changes to a disposable MySQL rehearsal, inspect `information_schema.columns` and verify `user_id` has no null values. If `documentos.uploadado_por_id` is absent, apply `migrations/20261127_document_uploader_scope.sql` first; if it exists, skip that variant. Then run this duplicate preflight and stop if any row is returned; do not delete or merge records automatically. The idempotency migration backfills null uploaders from `user_id` before building the index:

```sql
SELECT tenant_id, COALESCE(uploadado_por_id, user_id) AS uploader_id, processo_id,
       LOWER(SUBSTRING(url_arquivo, 18, 36)) AS stored_file_id, COUNT(*) AS duplicate_count
FROM documentos
WHERE url_arquivo REGEXP '^/v1/lex/arquivos/[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$'
GROUP BY tenant_id, COALESCE(uploadado_por_id, user_id), processo_id, LOWER(SUBSTRING(url_arquivo, 18, 36))
HAVING COUNT(*) > 1;
```

Also verify the column and index are absent, inspect `documentos` column types/charset, snapshot the disposable schema, and use only the guarded executor. MySQL DDL may partially commit; on any failure discard and recreate the disposable schema. Rollback in that disposable schema is `DROP INDEX uq_documento_stored_file_scope ON documentos` followed by `ALTER TABLE documentos DROP COLUMN stored_file_id`; if the uploader-scope variant was applied, also drop `uploadado_por_id` only after confirming the isolated snapshot contains no data requiring it. The migration remains unapplied; service rollout must wait for rehearsal, code/schema compatibility checks and Gate 1 evidence.

## Document metadata migration static contract
The unapplied idempotency backfill and duplicate preflight now accept only canonical UUID URLs in the exact /v1/lex/arquivos/<uuid> shape. The svc-documentos static contract test compares both regular expressions, the UUID substring offset, the unique tenant/uploader/process/file index, and the optional uploader-column backfill. It passed 4/4, including stored_file_id MySQL type, ASCII charset, binary collation and nullable ORM parity; svc-arquivos SQL-to-ORM metadata migration contract passed 2/2. These are source-level checks only and do not execute SQL, validate MySQL DDL/charset behavior, or authorize a rehearsal. The migrations remain unapplied.
