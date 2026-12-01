-- Aplicar somente após preflight em banco isolado; não há create_all no startup.
CREATE TABLE tabelas_parametros_calculo (
  id CHAR(36) NOT NULL PRIMARY KEY,
  tenant_id CHAR(36) NOT NULL,
  created_by CHAR(36) NOT NULL,
  name VARCHAR(120) NOT NULL,
  calculator_type VARCHAR(40) NOT NULL,
  version INT NOT NULL,
  valid_from CHAR(10) NOT NULL,
  valid_until CHAR(10) NULL,
  parameters JSON NOT NULL,
  source_description VARCHAR(500) NOT NULL,
  created_at DATETIME NOT NULL,
  UNIQUE KEY uq_tabelas_parametros_versao (tenant_id, name, calculator_type, version),
  INDEX ix_tabelas_parametros_tenant_tipo_vigencia (tenant_id, calculator_type, valid_from)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE memorias_calculo (
  id CHAR(36) NOT NULL PRIMARY KEY,
  tenant_id CHAR(36) NOT NULL,
  created_by CHAR(36) NOT NULL,
  process_id CHAR(36) NULL,
  client_id CHAR(36) NULL,
  parameter_set_id CHAR(36) NULL,
  calculator_type VARCHAR(40) NOT NULL,
  engine_version VARCHAR(20) NOT NULL,
  title VARCHAR(180) NOT NULL,
  input_snapshot JSON NOT NULL,
  parameter_snapshot JSON NOT NULL,
  result_snapshot JSON NOT NULL,
  snapshot_sha256 CHAR(64) NOT NULL,
  result_cents BIGINT NULL,
  created_at DATETIME NOT NULL,
  INDEX ix_memorias_calculo_tenant_data (tenant_id, created_at),
  INDEX ix_memorias_calculo_tenant_processo (tenant_id, process_id),
  CONSTRAINT fk_memorias_tabela_parametros FOREIGN KEY (parameter_set_id) REFERENCES tabelas_parametros_calculo(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE eventos_outbox_calculo (
  id CHAR(36) NOT NULL PRIMARY KEY,
  tenant_id CHAR(36) NOT NULL,
  memory_id CHAR(36) NOT NULL,
  event_type VARCHAR(80) NOT NULL,
  idempotency_key VARCHAR(120) NOT NULL,
  payload JSON NOT NULL,
  created_at DATETIME NOT NULL,
  published_at DATETIME NULL,
  UNIQUE KEY uq_eventos_outbox_calculo_idempotencia (tenant_id, idempotency_key),
  INDEX ix_eventos_outbox_calculo_pendentes (published_at, created_at),
  CONSTRAINT fk_eventos_outbox_memoria FOREIGN KEY (memory_id) REFERENCES memorias_calculo(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
