# Base de conhecimento — svc-documentos

## Visão geral

O serviço possui dois fluxos: metadados de documentos vinculados a processos e análise documental conversacional. `main.py` na raiz continua sendo o ponto de entrada compatível com `uvicorn main:app`.

## Modelo de dados

`documentos` armazena tenant, usuário, escritório, processo, nome, tipo, status, URL, tamanho e timestamps. A análise usa `analise_documentos_conversas`, `analise_documentos_arquivos` e `analise_documentos_mensagens`, com índices por proprietário e conversa. Os modelos preservam os nomes de tabela e campos legados.

## Contratos

- CRUD de documentos: `/v1/lex/documentos` e operações `/get`, `/by-processo`, `/update`, `/delete`.
- Análise documental: `/k1/lex/analise-documentos/conversas`, com recursos de upload, mensagens e remoção de documentos.
- Health check: `GET /health`, resposta `{"status":"ok","service":"svc-documentos"}`.
- Os schemas e caminhos atuais mantêm os nomes camelCase de entrada/saída e os enums `tipo_doc_enum` e `status_doc_enum`.

## Segurança e processamento

As rotas autenticadas usam JWT e o guard de acesso/trial disponível no ambiente. O fluxo de análise restringe acesso ao advogado e filtra conversas/documentos por `tenant_id` e `user_id`. Uploads aplicam limites de bytes, páginas e conteúdo. PDF pode usar extração textual ou OCR; DOCX, TXT e Markdown usam os leitores implementados no roteador.

As chaves pessoais de IA são obtidas do banco compartilhado e descriptografadas conforme `KEALEX_API_KEYS_ENCRYPTION_KEY`, `KEALEX_JWT_SECRET` ou `KEALEX_SECRET_KEY`, com o sufixo legado `:user-api-keys:v1` quando derivadas. Nunca registrar chaves, JWTs ou conteúdo confidencial dos documentos.

Uploads da análise documental exigem configuração individual do Google Drive. O serviço aceita JSON `authorized_user` (OAuth2 com `client_id`, `client_secret` e `refresh_token`) e `service_account`; credenciais são criptografadas antes de persistir e nunca são devolvidas pela API. `KEALEX_GOOGLE_DRIVE_ENCRYPTION_KEY` pode fornecer uma chave Fernet dedicada. Se não estiver definida, a chave é derivada de `KEALEX_SECRET_KEY`/`KEALEX_JWT_SECRET`; mantenha esse segredo estável entre réplicas e implantações. O arquivo original é enviado ao Drive e sua referência é salva junto dos trechos extraídos. Remover o documento da análise também remove o arquivo do Drive.

O chat usa processamento Python controlado no backend (extração/OCR, divisão em trechos, recuperação contextual e chamada ao provedor de IA). Não é exposto um servidor Jupyter nem execução de notebook/código arbitrário. Habilite a Google Drive API no projeto Google. Para conta de serviço, compartilhe a pasta de destino com o e-mail da conta; para OAuth2, use credencial de usuário autorizado com refresh token e escopo `drive.file`.

## Configuração e operação

O banco usa `KEALEX_DATABASE_URL` ou `KEALEX_DB_HOST`, `KEALEX_DB_NAME`, `KEALEX_DB_USER`, `KEALEX_DB_PASSWORD` e `KEALEX_DB_PORT` opcional. O segredo JWT obrigatório é `KEALEX_SECRET_KEY` ou `KEALEX_JWT_SECRET`.

Antes do deploy, aplique `migrations/add_google_drive_analysis.sql` uma vez em cada banco existente. A migration adiciona as referências do Drive à tabela de arquivos e cria o armazenamento de credenciais criptografadas. Em instalações novas, o SQLAlchemy também cria essas estruturas no startup.

Use Python 3.12, conforme o Dockerfile. Instale `requirements.txt`, rode `python -m unittest discover -s tests -v` e gere a imagem com `docker build -t svc-documentos:teste .` no diretório do serviço.

## Document CRUD ownership

The legacy metadata CRUD uses `tenant_id` plus `uploadado_por_id` for list/get/update/delete. This mirrors svc-arquivos owner-only access so metadata cannot expose file names or paths from another user in the same office. Creation permits staff roles only, validates process tenant ownership, and checks lawyer ownership. Cross-user office sharing remains a pending product/security decision.

Successful document metadata list, read, update, link and delete operations record `metadata_list`, `metadata_access`, `metadata_update`, `link`, `unlink` or `metadata_delete` in the existing `kealex_file_audit_events` table. Events contain only tenant, actor, opaque file ID when applicable, action and timestamp. Events are committed with the associated write; unlink removes metadata but retains stored bytes. These writes require the tables from `migrations/create_kealex_file_metadata.sql`, which remains unapplied until the isolated migration gate is passed. SQLite scope tests verify the events, and that unlink does not delete stored-file metadata.

## K1 compatibility route aliases

CRUD routes now expose both `/v1/lex/documentos` and `/k1/lex/documentos` paths with the same tenant/user/process authorization. No schema or response shape changed.

## Antimalware on analysis uploads

Conversation file uploads are scanned through private ClamAV `INSTREAM` before document parsing or Google Drive transfer. The scanner uses `KEALEX_CLAMD_HOST`, `KEALEX_CLAMD_PORT` (default `3310`) and `KEALEX_CLAMD_TIMEOUT_SECONDS` (default `120`). Missing/unavailable scanner fails closed with HTTP 503, a malware verdict returns 422, and the temporary scan file is removed. Compose passes these variables to the service with an empty host by default; configure a private daemon before enabling this upload flow. Local tests mock scanner/Drive and do not prove daemon runtime, malware signatures, proxy behavior or live provider disclosure.

## Google upload OAuth credential response

`POST /api/v1/integrations/google/upload/callback` returns the short-lived exchange result (`client_secret` and Google `refresh_token`) only to the authenticated lawyer whose signed OAuth state matches the same tenant and user. The SPA uses the result in memory to save the credential through the encrypted configuration path. The response sets `Cache-Control: no-store`, `Pragma: no-cache` and `Referrer-Policy: no-referrer` on success and error responses; do not persist this payload in browser storage or logs.
