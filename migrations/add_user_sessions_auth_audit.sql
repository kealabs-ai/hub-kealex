-- Sessões por ociosidade e auditoria de autenticação (svc-auth).
-- Aplicar em um banco isolado primeiro. Idempotente: pode ser executado de novo.
-- Não altera tabelas existentes. Não grava tokens: só hashes SHA-256 do refresh token.

CREATE TABLE IF NOT EXISTS user_sessions (
  id VARCHAR(36) NOT NULL,
  user_id VARCHAR(36) NOT NULL,
  tenant_id VARCHAR(36) NOT NULL,
  refresh_token_hash VARCHAR(64) NOT NULL,
  previous_token_hash VARCHAR(64) NULL,
  created_at DATETIME NOT NULL,
  last_activity_at DATETIME NOT NULL,
  remember_me TINYINT(1) NOT NULL DEFAULT 0,
  ip VARCHAR(45) NULL,
  user_agent VARCHAR(255) NULL,
  rotated_at DATETIME NULL,
  revoked_at DATETIME NULL,
  revoked_reason VARCHAR(32) NULL,
  PRIMARY KEY (id),
  INDEX ix_user_sessions_user_id (user_id),
  INDEX ix_user_sessions_tenant_id (tenant_id),
  INDEX ix_user_sessions_refresh_token_hash (refresh_token_hash),
  INDEX ix_user_sessions_previous_token_hash (previous_token_hash),
  INDEX ix_user_sessions_last_activity_at (last_activity_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS auth_audit_log (
  id BIGINT NOT NULL AUTO_INCREMENT,
  user_id VARCHAR(36) NULL,
  tenant_id VARCHAR(36) NULL,
  session_id VARCHAR(36) NULL,
  event VARCHAR(32) NOT NULL,
  ip VARCHAR(45) NULL,
  user_agent VARCHAR(255) NULL,
  created_at DATETIME NOT NULL,
  PRIMARY KEY (id),
  INDEX ix_auth_audit_log_user_id (user_id),
  INDEX ix_auth_audit_log_tenant_id (tenant_id),
  INDEX ix_auth_audit_log_session_id (session_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
