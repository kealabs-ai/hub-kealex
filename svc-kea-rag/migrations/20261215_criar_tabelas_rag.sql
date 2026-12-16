-- svc-kea-rag: registro dos documentos indexados (fonte da verdade para escopo e citações).
-- Os trechos e vetores ficam no Weaviate (collection KeaDocumentChunk, um tenant por tenant_id).
-- Esta migração ainda não foi aplicada em nenhum banco: pode ser editada até a primeira aplicação.
-- Aplicar em banco isolado antes do deploy. Não há create_all no startup do serviço.
-- Rollback: DROP TABLE rag_documentos; (não afeta dados de outros serviços; remover também a collection do Weaviate se necessário)

CREATE TABLE IF NOT EXISTS rag_documentos (
    id CHAR(36) NOT NULL PRIMARY KEY,
    tenant_id CHAR(36) NOT NULL,
    owner_user_id CHAR(36) NOT NULL,
    processo_id CHAR(36) NULL,
    titulo VARCHAR(255) NOT NULL,
    content_sha256 CHAR(64) NOT NULL,
    chunk_count INT NOT NULL DEFAULT 0,
    modelo_embedding VARCHAR(100) NOT NULL,
    created_at DATETIME NOT NULL,
    KEY ix_rag_documentos_tenant_owner (tenant_id, owner_user_id),
    KEY ix_rag_documentos_tenant_processo (tenant_id, processo_id),
    KEY ix_rag_documentos_tenant_created (tenant_id, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
