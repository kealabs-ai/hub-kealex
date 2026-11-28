CREATE TABLE IF NOT EXISTS kealex_stored_files (
  id CHAR(36) NOT NULL PRIMARY KEY,
  tenant_id CHAR(36) NOT NULL,
  uploaded_by_id CHAR(36) NOT NULL,
  original_name VARCHAR(255) NOT NULL,
  content_type VARCHAR(127) NOT NULL,
  size_bytes INT NOT NULL,
  sha256 CHAR(64) NOT NULL,
  process_id CHAR(36) NULL,
  idempotency_key VARCHAR(128) NULL,
  created_at DATETIME(6) NOT NULL,
  deleted_at DATETIME(6) NULL,
  INDEX ix_kealex_stored_files_owner (tenant_id, uploaded_by_id, created_at),
  INDEX ix_kealex_stored_files_process (tenant_id, process_id, deleted_at),
  UNIQUE INDEX uq_kealex_stored_files_idempotency (tenant_id, uploaded_by_id, idempotency_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS kealex_file_audit_events (
  id CHAR(36) NOT NULL PRIMARY KEY,
  tenant_id CHAR(36) NOT NULL,
  actor_id CHAR(36) NOT NULL,
  file_id CHAR(36) NULL,
  action VARCHAR(32) NOT NULL,
  occurred_at DATETIME(6) NOT NULL,
  INDEX ix_kealex_file_audit_tenant_time (tenant_id, occurred_at),
  INDEX ix_kealex_file_audit_file_time (file_id, occurred_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
