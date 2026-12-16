# svc-documentos

## Responsabilidade

Gerenciar metadados de documentos associados a processos e oferecer análise documental assistida, com conversas, uploads e consulta contextual.

## Camadas

- API e endpoints: `app/api/routes/`
- Schemas HTTP: `app/api/schemas/`
- Casos de uso e apresentação: `app/application/use_cases/`
- Entidades de domínio: `app/domain/entities/`
- Persistência: `app/infrastructure/database/`
- Segurança e JWT: `app/api/dependencies.py`
- Configuração: `app/core/config.py`

## Componentes

- `document_routes.py`: CRUD e consultas de documentos de processos.
- `document_analysis_routes.py`: análise documental, upload e extração de arquivos, conversas, integração Google Drive e interação com provedores de IA.
- `analysis_model.py`: conversas, mensagens, arquivos processados, referências no Google Drive e credenciais criptografadas.
- `google_drive.py`: criptografia de credenciais, autenticação OAuth2/conta de serviço e operações de arquivo no Drive.
- `document_presenter.py`: formato de resposta do CRUD.
- `document.py`: enums de tipo e status dos documentos.

## Dependências

- Banco MySQL compartilhado via `KEALEX_DATABASE_URL` ou `KEALEX_DB_*`.
- JWT HS256 via `KEALEX_SECRET_KEY` ou `KEALEX_JWT_SECRET`.
- Provedores de IA e chaves configurados pelo serviço de configurações.
- Google Drive API habilitada; credenciais por usuário no Perfil (`authorized_user` OAuth2 ou `service_account`).
- `KEALEX_GOOGLE_DRIVE_ENCRYPTION_KEY` opcional (chave Fernet dedicada). Se ausente, as credenciais são criptografadas com chave derivada de `KEALEX_SECRET_KEY`/`KEALEX_JWT_SECRET`; a chave deve permanecer estável entre deploys.
- Tesseract e `antiword` para OCR e compatibilidade com formatos suportados pela imagem Docker.

## Regras

- Consultas e alterações devem permanecer isoladas por tenant e usuário autenticado.
- O processo associado ao documento precisa pertencer ao tenant autenticado.
- Preserve enum names, tabelas, campos e relações lógicas existentes; mudanças de schema exigem migração versionada.
- A análise de conversas é restrita ao perfil advogado e ao proprietário/tenant dos registros.
- Cada upload da análise é armazenado no Drive do usuário antes de registrar seus metadados. As credenciais nunca são retornadas pela API; remover arquivos da conversa também os remove do Drive.
- O pipeline de análise é processamento Python controlado (extração/OCR, recuperação de trechos e IA); o serviço não disponibiliza execução arbitrária de notebooks Jupyter.
- Preserve os caminhos `/v1/lex/documentos`, `/k1/lex/analise-documentos` e `GET /health`.
- Conteúdo enviado para extração e provedores externos não deve expor credenciais ou dados fora do escopo autorizado.

## Como alterar

- Endpoints CRUD: `app/api/routes/document_routes.py`.
- Endpoints de análise: `app/api/routes/document_analysis_routes.py`.
- Integração Google Drive: `app/infrastructure/google_drive.py` e schema `app/api/schemas/google_drive_schema.py`.
- Schemas HTTP: `app/api/schemas/`.
- Apresentação de documentos: `app/application/use_cases/document_presenter.py`.
- Enums de domínio: `app/domain/entities/document.py`.
- Modelos e sessões: `app/infrastructure/database/`.
- Configuração e autenticação: `app/core/config.py` e `app/api/dependencies.py`.

## Testes e build

O Dockerfile usa Python 3.12. Após instalar `requirements.txt`, execute a partir da raiz do serviço:

```powershell
python -m unittest discover -s tests -v
docker build -t svc-documentos:teste .
```

Antes de atualizar um banco existente, aplique `migrations/add_google_drive_analysis.sql` uma vez. Para gerar uma chave Fernet dedicada, use `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` e configure o resultado como segredo do ambiente.

## Document metadata authorization

Document metadata reads, updates and deletes are scoped by both the signed tenant and `uploadado_por_id`, matching the owner-only byte storage policy. Creation is limited to staff roles and validates that the process belongs to the token tenant; lawyer tokens must also own the process. Client-role creation is denied until the user-to-client association is defined. Route paths and response fields are unchanged.

- The CRUD router preserves the `/v1/lex/documentos` contract and also registers `/k1/lex/documentos` compatibility aliases. Both paths execute the same authorization and persistence handlers.

## Antimalware before analysis upload

PDF, DOC, DOCX, TXT and Markdown conversation uploads are staged temporarily and scanned with the private ClamAV daemon before extraction or Google Drive upload. A malware verdict returns HTTP 422; an unset or unavailable scanner returns HTTP 503. Temporary bytes are removed on every result. Configure `KEALEX_CLAMD_HOST`, `KEALEX_CLAMD_PORT` (default `3310`) and `KEALEX_CLAMD_TIMEOUT_SECONDS` (default `120`); an empty host deliberately blocks uploads. Protocol and route tests use a local mock and do not validate a real daemon or signature freshness. Route regression also verifies that another user in the same tenant and the same user under another tenant receive 404 before scanner or Drive access when uploading to an unauthorized conversation.

### Link replay audit parity - 2026-11-27
Both `svc-documentos` and the central fallback now record `link_replay` when an idempotent repeat returns the already linked document, including after recovering a concurrent unique-constraint winner. SQLite scope/central regressions passed 18/18 and 13/13 respectively. No schema change, shared DB access, migration or deployment occurred.

## Authoritative file size for document metadata - 2026-11-27
Both the canonical `svc-documentos` writer and central compatibility fallback now derive `documentos.tamanho_bytes` from `kealex_stored_files.size_bytes` after validating file owner, tenant, process and active state. Client-supplied size remains accepted for HTTP compatibility but is not persisted as authoritative metadata. Regression tests deliberately submit a mismatched value; central tests passed 13/13, canonical scope tests 18/18, and the cross-service vertical upload/retry/link/list/download flow passed 1/1. No schema change, shared DB access, migration or deploy occurred. The update depends on the existing file-metadata schema and remains behind isolated MySQL/profile gates.

## Análise documental e svc-kea-rag

Cada documento enviado à análise é indexado no `svc-kea-rag` (rede interna) com o texto extraído; o `rag_documento_id` fica em `analise_documentos_arquivos`. A pergunta busca trechos restritos aos ids da própria conversa, e a citação usa o nome do documento gravado no MySQL. O token da sessão é repassado ao RAG, que valida tenant, papel e escopo.

Configuração: `KEALEX_RAG_BASE_URL` (padrão no compose `http://kealex-svc-kea-rag:8000`) e `KEALEX_RAG_TIMEOUT_SECONDS` (padrão `60`). Sem URL, uploads e perguntas falham fechados com HTTP 503. Textos acima de 200.000 caracteres são recusados com HTTP 413 antes da indexação.

Falhas: indisponibilidade do RAG retorna 503 sem detalhes de rede. Se a gravação no MySQL falhar após a indexação, o documento é removido do RAG (compensação). Remover documento ou conversa apaga primeiro no RAG e só depois no MySQL, então repetir a operação após falha é seguro. Documentos anteriores à migração `migrations/add_rag_analise_documentos.sql` têm `rag_documento_id` nulo e usam o texto local. Aplique a migração antes de publicar.

Limitação conhecida: sem limpeza periódica, um crash entre a indexação e o commit pode deixar um documento órfão no RAG.
