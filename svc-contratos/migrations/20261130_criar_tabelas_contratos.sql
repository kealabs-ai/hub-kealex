-- Apply only after reviewing the actual target schema on an isolated database.
CREATE TABLE modelos_contratos (
  id CHAR(36) NOT NULL PRIMARY KEY,
  tenant_id CHAR(36) NOT NULL,
  name VARCHAR(180) NOT NULL,
  kind VARCHAR(40) NOT NULL,
  version INT NOT NULL DEFAULT 1,
  content LONGTEXT NOT NULL,
  variables JSON NOT NULL,
  active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at DATETIME(6) NOT NULL,
  INDEX ix_modelos_contratos_tenant_tipo_ativo (tenant_id, kind, active)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE contratos (
  id CHAR(36) NOT NULL PRIMARY KEY,
  tenant_id CHAR(36) NOT NULL,
  created_by CHAR(36) NOT NULL,
  client_id CHAR(36) NOT NULL,
  process_id CHAR(36) NULL,
  template_id CHAR(36) NULL,
  title VARCHAR(180) NOT NULL,
  kind VARCHAR(40) NOT NULL,
  status VARCHAR(32) NOT NULL,
  version INT NOT NULL DEFAULT 1,
  content LONGTEXT NOT NULL,
  original_sha256 CHAR(64) NULL,
  final_sha256 CHAR(64) NULL,
  final_file_key VARCHAR(240) NULL,
  expires_at DATETIME(6) NULL,
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL,
  INDEX ix_contratos_tenant_status_criado (tenant_id, status, created_at),
  INDEX ix_contratos_tenant_cliente (tenant_id, client_id),
  CONSTRAINT fk_contratos_modelo FOREIGN KEY (template_id) REFERENCES modelos_contratos(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE contrato_signatarios (
  id CHAR(36) NOT NULL PRIMARY KEY,
  tenant_id CHAR(36) NOT NULL,
  contract_id CHAR(36) NOT NULL,
  name VARCHAR(180) NOT NULL,
  email VARCHAR(254) NOT NULL,
  role VARCHAR(32) NOT NULL,
  order_index INT NOT NULL DEFAULT 1,
  token_hash CHAR(64) NULL,
  status VARCHAR(24) NOT NULL DEFAULT 'pending',
  signed_at DATETIME(6) NULL,
  INDEX ix_contrato_signatarios_tenant_contrato (tenant_id, contract_id),
  CONSTRAINT fk_signatarios_contrato FOREIGN KEY (contract_id) REFERENCES contratos(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE eventos_assinatura (
  id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  tenant_id CHAR(36) NOT NULL,
  contract_id CHAR(36) NOT NULL,
  signer_id CHAR(36) NULL,
  event_type VARCHAR(48) NOT NULL,
  occurred_at DATETIME(6) NOT NULL,
  ip_address VARCHAR(45) NULL,
  user_agent VARCHAR(500) NULL,
  document_sha256 CHAR(64) NULL,
  evidence JSON NOT NULL,
  INDEX ix_eventos_assinatura_tenant_contrato_data (tenant_id, contract_id, occurred_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE termos_financeiros_contrato (
  id CHAR(36) NOT NULL PRIMARY KEY,
  tenant_id CHAR(36) NOT NULL,
  contract_id CHAR(36) NOT NULL UNIQUE,
  fixed_cents INT NULL,
  entry_cents INT NULL,
  installments INT NULL,
  first_due_date CHAR(10) NULL,
  success_percent DECIMAL(7,4) NULL,
  recurrence JSON NULL,
  cost_center_id CHAR(36) NULL,
  CONSTRAINT fk_termos_financeiros_contrato FOREIGN KEY (contract_id) REFERENCES contratos(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE eventos_outbox_contrato (
  id CHAR(36) NOT NULL PRIMARY KEY,
  tenant_id CHAR(36) NOT NULL,
  aggregate_id CHAR(36) NOT NULL,
  event_type VARCHAR(80) NOT NULL,
  idempotency_key VARCHAR(120) NOT NULL,
  payload JSON NOT NULL,
  published_at DATETIME(6) NULL,
  attempts INT NOT NULL DEFAULT 0,
  created_at DATETIME(6) NOT NULL,
  UNIQUE KEY uq_eventos_outbox_tenant_idempotencia (tenant_id, idempotency_key),
  INDEX ix_eventos_outbox_pendentes (published_at, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
