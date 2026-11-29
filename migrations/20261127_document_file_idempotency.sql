-- Add an indexed file UUID to make document metadata retries concurrency-safe.
-- Before running, execute the duplicate preflight in docs/kealex-2.0/MIGRATION_PLAN.md.
-- Never run against shared, staging-with-real-data, or production databases.
ALTER TABLE documentos
  ADD COLUMN stored_file_id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NULL AFTER url_arquivo;

UPDATE documentos
SET uploadado_por_id = user_id
WHERE uploadado_por_id IS NULL;

UPDATE documentos
SET stored_file_id = LOWER(SUBSTRING(url_arquivo, 18, 36))
WHERE url_arquivo REGEXP '^/v1/lex/arquivos/[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$';

CREATE UNIQUE INDEX uq_documento_stored_file_scope
  ON documentos (tenant_id, uploadado_por_id, processo_id, stored_file_id);
