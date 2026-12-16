-- Integração da análise documental com o svc-kea-rag.
-- Aplicar antes de publicar o svc-documentos com KEALEX_RAG_BASE_URL configurada.
-- Documentos anteriores ficam com rag_documento_id NULL e continuam usando o texto local.
ALTER TABLE analise_documentos_arquivos
    ADD COLUMN rag_documento_id VARCHAR(36) NULL,
    ADD INDEX ix_analise_documentos_arquivos_rag_documento_id (rag_documento_id);
