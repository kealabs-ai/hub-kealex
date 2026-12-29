-- Atendimentos registrados pelo advogado (módulo Atendimento).
-- Migração versionada: não depende de create_all. Revisar e aplicar antes do deploy.
CREATE TABLE IF NOT EXISTS atendimentos (
    id VARCHAR(36) NOT NULL,
    tenant_id VARCHAR(36) NOT NULL,
    user_id VARCHAR(36) NOT NULL,
    nome VARCHAR(120) NOT NULL,
    telefone VARCHAR(11) NOT NULL,
    horario DATETIME NOT NULL,
    descricao TEXT NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    INDEX ix_atendimentos_tenant_user_horario (tenant_id, user_id, horario)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
