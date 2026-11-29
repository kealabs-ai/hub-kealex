-- Apply only when information_schema confirms documentos.uploadado_por_id is absent.
-- This variant supports schemas initially created by the central ORM.
-- Never run against shared, staging-with-real-data, or production databases.
ALTER TABLE documentos
  ADD COLUMN uploadado_por_id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NULL AFTER user_id;

UPDATE documentos
SET uploadado_por_id = user_id
WHERE uploadado_por_id IS NULL;
