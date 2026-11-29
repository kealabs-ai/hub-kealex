# Static OpenAPI inventory of microservices (R0)

**Extraction date:** 2026-11-27. **Scope:** schemas generated locally with `app.openapi()` for microservices that imported with available dependencies.

Extracted **12 of 14 services**, with **199 paths and 242 operations**; 221 operations declare an OpenAPI security scheme. This describes only the in-memory app contract: missing `security` does not prove public/private access, and a declared scheme does not prove correct tenant/role authorization.

The extraction imported modules and called `app.openapi()`; it did not run lifespan/startup, open a database connection, or call providers. Database and secret environment variables were replaced with synthetic values for the process. No URL was used to connect.

## Services without OpenAPI in this environment

| Service | Observed reason |
|---|---|
| `svc-configuracoes` | `ModuleNotFoundError: No module named 'google'` |
| `svc-repositorios` | `ModuleNotFoundError: No module named 'aiofiles'` |

These 2 services could not emit OpenAPI because dependencies are missing; no packages were installed and there was no network access. Their route decorator method/path declarations are listed separately below. Request/response schemas and security declarations remain unavailable for these operations.

## Published operations

### `svc-activities` - 25 paths, 33 operations

| Method | Path | Declared security | Parameters | Request body | Operation |
|---|---|---|---|---|---|
| `GET` | `/activities` | `HTTPBearer` | `query:status` | `-` | List Activities |
| `POST` | `/activities` | `HTTPBearer` | `-` | `application/json :: ActivityCreate` | Create Activity |
| `GET` | `/activities/columns` | `HTTPBearer` | `-` | `-` | List Activity Columns |
| `POST` | `/activities/columns` | `HTTPBearer` | `-` | `application/json :: ActivityColumnCreate` | Create Activity Column |
| `POST` | `/activities/columns/delete` | `HTTPBearer` | `-` | `application/json :: ActivityColumnDelete` | Delete Activity Column |
| `POST` | `/activities/columns/update` | `HTTPBearer` | `-` | `application/json :: ActivityColumnUpdate` | Update Activity Column |
| `POST` | `/activities/delete` | `HTTPBearer` | `-` | `application/json :: ActivityDelete` | Delete Activity |
| `POST` | `/activities/update` | `HTTPBearer` | `-` | `application/json :: ActivityUpdate` | Update Activity |
| `GET` | `/api/activities` | `HTTPBearer` | `query:status` | `-` | List Activities |
| `POST` | `/api/activities` | `HTTPBearer` | `-` | `application/json :: ActivityCreate` | Create Activity |
| `GET` | `/api/activities/columns` | `HTTPBearer` | `-` | `-` | List Activity Columns |
| `POST` | `/api/activities/columns` | `HTTPBearer` | `-` | `application/json :: ActivityColumnCreate` | Create Activity Column |
| `POST` | `/api/activities/columns/delete` | `HTTPBearer` | `-` | `application/json :: ActivityColumnDelete` | Delete Activity Column |
| `POST` | `/api/activities/columns/update` | `HTTPBearer` | `-` | `application/json :: ActivityColumnUpdate` | Update Activity Column |
| `POST` | `/api/activities/delete` | `HTTPBearer` | `-` | `application/json :: ActivityDelete` | Delete Activity |
| `POST` | `/api/activities/update` | `HTTPBearer` | `-` | `application/json :: ActivityUpdate` | Update Activity |
| `GET` | `/health` | `not declared` | `-` | `-` | Health |
| `GET` | `/k1/lex/activities` | `HTTPBearer` | `query:status` | `-` | List Activities |
| `POST` | `/k1/lex/activities` | `HTTPBearer` | `-` | `application/json :: ActivityCreate` | Create Activity |
| `GET` | `/k1/lex/activities/columns` | `HTTPBearer` | `-` | `-` | List Activity Columns |
| `POST` | `/k1/lex/activities/columns` | `HTTPBearer` | `-` | `application/json :: ActivityColumnCreate` | Create Activity Column |
| `POST` | `/k1/lex/activities/columns/delete` | `HTTPBearer` | `-` | `application/json :: ActivityColumnDelete` | Delete Activity Column |
| `POST` | `/k1/lex/activities/columns/update` | `HTTPBearer` | `-` | `application/json :: ActivityColumnUpdate` | Update Activity Column |
| `POST` | `/k1/lex/activities/delete` | `HTTPBearer` | `-` | `application/json :: ActivityDelete` | Delete Activity |
| `POST` | `/k1/lex/activities/update` | `HTTPBearer` | `-` | `application/json :: ActivityUpdate` | Update Activity |
| `GET` | `/v1/lex/activities` | `HTTPBearer` | `query:status` | `-` | List Activities |
| `POST` | `/v1/lex/activities` | `HTTPBearer` | `-` | `application/json :: ActivityCreate` | Create Activity |
| `GET` | `/v1/lex/activities/columns` | `HTTPBearer` | `-` | `-` | List Activity Columns |
| `POST` | `/v1/lex/activities/columns` | `HTTPBearer` | `-` | `application/json :: ActivityColumnCreate` | Create Activity Column |
| `POST` | `/v1/lex/activities/columns/delete` | `HTTPBearer` | `-` | `application/json :: ActivityColumnDelete` | Delete Activity Column |
| `POST` | `/v1/lex/activities/columns/update` | `HTTPBearer` | `-` | `application/json :: ActivityColumnUpdate` | Update Activity Column |
| `POST` | `/v1/lex/activities/delete` | `HTTPBearer` | `-` | `application/json :: ActivityDelete` | Delete Activity |
| `POST` | `/v1/lex/activities/update` | `HTTPBearer` | `-` | `application/json :: ActivityUpdate` | Update Activity |

### `svc-arquivos` - 3 paths, 5 operations

| Method | Path | Declared security | Parameters | Request body | Operation |
|---|---|---|---|---|---|
| `GET` | `/health` | `not declared` | `-` | `-` | Health |
| `GET` | `/v1/lex/arquivos` | `HTTPBearer` | `query:process_id` | `-` | List Files |
| `POST` | `/v1/lex/arquivos` | `HTTPBearer` | `query:process_id, header:Idempotency-Key` | `multipart/form-data :: Body_upload_v1_lex_arquivos_post` | Upload |
| `DELETE` | `/v1/lex/arquivos/{file_id}` | `HTTPBearer` | `path:file_id*` | `-` | Delete |
| `GET` | `/v1/lex/arquivos/{file_id}` | `HTTPBearer` | `path:file_id*` | `-` | Download |

### `svc-auth` - 15 paths, 15 operations

| Method | Path | Declared security | Parameters | Request body | Operation |
|---|---|---|---|---|---|
| `GET` | `/health` | `not declared` | `-` | `-` | Health Simple |
| `POST` | `/k1/lex/auth/asaas-webhook` | `not declared` | `header:asaas-access-token` | `-` | Asaas Webhook |
| `POST` | `/k1/lex/auth/assinar` | `HTTPBearer` | `-` | `application/json :: AssinarIn` | Assinar |
| `POST` | `/k1/lex/auth/assinar-pix` | `HTTPBearer` | `-` | `application/json :: AssinarPixIn` | Assinar Pix |
| `GET` | `/k1/lex/auth/assinatura` | `HTTPBearer` | `-` | `-` | Get Assinatura |
| `POST` | `/k1/lex/auth/assinatura/reativar` | `HTTPBearer` | `-` | `application/json` | Reativar Assinatura |
| `POST` | `/k1/lex/auth/ativar` | `HTTPBearer` | `-` | `-` | Ativar Usuario |
| `GET` | `/k1/lex/auth/billing-profile` | `HTTPBearer` | `-` | `-` | Billing Profile |
| `GET` | `/k1/lex/auth/billing-status` | `HTTPBearer` | `-` | `-` | Billing Status |
| `POST` | `/k1/lex/auth/criar-cliente-asaas` | `HTTPBearer` | `-` | `application/json :: HolderInfoIn` | Criar Cliente Asaas |
| `POST` | `/k1/lex/auth/login` | `not declared` | `-` | `application/json :: LoginIn` | Login |
| `GET` | `/k1/lex/auth/me` | `HTTPBearer` | `-` | `-` | Me |
| `POST` | `/k1/lex/auth/pre-register` | `not declared` | `-` | `application/json :: PreRegisterIn` | Pre Register |
| `POST` | `/k1/lex/auth/register` | `not declared` | `-` | `application/json :: RegisterIn` | Register |
| `GET` | `/k1/lex/health` | `not declared` | `-` | `-` | Health |

### `svc-clientes` - 19 paths, 22 operations

| Method | Path | Declared security | Parameters | Request body | Operation |
|---|---|---|---|---|---|
| `GET` | `/clientes` | `HTTPBearer` | `-` | `-` | List Clientes |
| `POST` | `/clientes` | `HTTPBearer` | `-` | `application/json :: ClienteIn` | Create Cliente |
| `GET` | `/clientes/cep/{cep}` | `HTTPBearer` | `path:cep*` | `-` | Lookup Cep |
| `POST` | `/clientes/delete` | `HTTPBearer` | `-` | `application/json :: ClienteDeleteIn` | Delete Cliente |
| `POST` | `/clientes/get` | `HTTPBearer` | `-` | `application/json :: ClienteGetIn` | Get Cliente |
| `GET` | `/clientes/search` | `HTTPBearer` | `query:q, query:page, query:page_size` | `-` | Search Clientes |
| `POST` | `/clientes/update` | `HTTPBearer` | `-` | `application/json :: ClienteUpdate` | Update Cliente |
| `GET` | `/health` | `not declared` | `-` | `-` | Health |
| `GET` | `/k1/lex/clientes` | `HTTPBearer` | `-` | `-` | List Clientes |
| `POST` | `/k1/lex/clientes` | `HTTPBearer` | `-` | `application/json :: ClienteIn` | Create Cliente |
| `GET` | `/k1/lex/clientes/cep/{cep}` | `HTTPBearer` | `path:cep*` | `-` | Lookup Cep |
| `POST` | `/k1/lex/clientes/delete` | `HTTPBearer` | `-` | `application/json :: ClienteDeleteIn` | Delete Cliente |
| `POST` | `/k1/lex/clientes/get` | `HTTPBearer` | `-` | `application/json :: ClienteGetIn` | Get Cliente |
| `GET` | `/k1/lex/clientes/search` | `HTTPBearer` | `query:q, query:page, query:page_size` | `-` | Search Clientes |
| `POST` | `/k1/lex/clientes/update` | `HTTPBearer` | `-` | `application/json :: ClienteUpdate` | Update Cliente |
| `GET` | `/v1/lex/clientes` | `HTTPBearer` | `-` | `-` | List Clientes |
| `POST` | `/v1/lex/clientes` | `HTTPBearer` | `-` | `application/json :: ClienteIn` | Create Cliente |
| `GET` | `/v1/lex/clientes/cep/{cep}` | `HTTPBearer` | `path:cep*` | `-` | Lookup Cep |
| `POST` | `/v1/lex/clientes/delete` | `HTTPBearer` | `-` | `application/json :: ClienteDeleteIn` | Delete Cliente |
| `POST` | `/v1/lex/clientes/get` | `HTTPBearer` | `-` | `application/json :: ClienteGetIn` | Get Cliente |
| `GET` | `/v1/lex/clientes/search` | `HTTPBearer` | `query:q, query:page, query:page_size` | `-` | Search Clientes |
| `POST` | `/v1/lex/clientes/update` | `HTTPBearer` | `-` | `application/json :: ClienteUpdate` | Update Cliente |

### `svc-cobrancas` - 19 paths, 21 operations

| Method | Path | Declared security | Parameters | Request body | Operation |
|---|---|---|---|---|---|
| `GET` | `/health` | `not declared` | `-` | `-` | Health |
| `GET` | `/k1/lex/cobrancas` | `HTTPBearer` | `-` | `-` | Listar Cobrancas |
| `POST` | `/k1/lex/cobrancas` | `HTTPBearer` | `-` | `application/json :: CobrancaIn` | Criar Cobranca |
| `POST` | `/k1/lex/cobrancas/cancelar` | `HTTPBearer` | `-` | `application/json` | Cancelar Cobranca |
| `POST` | `/k1/lex/cobrancas/get` | `HTTPBearer` | `-` | `application/json` | Get Cobranca |
| `POST` | `/k1/lex/cobrancas/marcar-pago` | `HTTPBearer` | `-` | `application/json` | Marcar Pago |
| `POST` | `/k1/lex/cobrancas/pagador` | `HTTPBearer` | `-` | `application/json :: CriarClientePagadorIn` | Criar Cliente Pagador |
| `POST` | `/k1/lex/cobrancas/pagamento` | `HTTPBearer` | `-` | `application/json :: PagamentoIn` | Criar Pagamento |
| `POST` | `/k1/lex/cobrancas/proxima-fase` | `HTTPBearer` | `-` | `application/json` | Proxima Fase Cobranca |
| `POST` | `/k1/lex/cobrancas/timeline` | `HTTPBearer` | `-` | `application/json` | Timeline Cobranca |
| `POST` | `/k1/lex/cobrancas/webhook` | `not declared` | `-` | `-` | Webhook Asaas |
| `GET` | `/v1/lex/cobrancas` | `HTTPBearer` | `-` | `-` | Listar Cobrancas |
| `POST` | `/v1/lex/cobrancas` | `HTTPBearer` | `-` | `application/json :: CobrancaIn` | Criar Cobranca |
| `POST` | `/v1/lex/cobrancas/cancelar` | `HTTPBearer` | `-` | `application/json` | Cancelar Cobranca |
| `POST` | `/v1/lex/cobrancas/get` | `HTTPBearer` | `-` | `application/json` | Get Cobranca |
| `POST` | `/v1/lex/cobrancas/marcar-pago` | `HTTPBearer` | `-` | `application/json` | Marcar Pago |
| `POST` | `/v1/lex/cobrancas/pagador` | `HTTPBearer` | `-` | `application/json :: CriarClientePagadorIn` | Criar Cliente Pagador |
| `POST` | `/v1/lex/cobrancas/pagamento` | `HTTPBearer` | `-` | `application/json :: PagamentoIn` | Criar Pagamento |
| `POST` | `/v1/lex/cobrancas/proxima-fase` | `HTTPBearer` | `-` | `application/json` | Proxima Fase Cobranca |
| `POST` | `/v1/lex/cobrancas/timeline` | `HTTPBearer` | `-` | `application/json` | Timeline Cobranca |
| `POST` | `/v1/lex/cobrancas/webhook` | `not declared` | `-` | `-` | Webhook Asaas |

### `svc-documentos` - 29 paths, 37 operations

| Method | Path | Declared security | Parameters | Request body | Operation |
|---|---|---|---|---|---|
| `GET` | `/api/v1/integrations/google/auth` | `HTTPBearer` | `-` | `-` | Google Auth |
| `GET` | `/api/v1/integrations/google/auth/url` | `HTTPBearer` | `-` | `-` | Google Auth Url |
| `GET` | `/api/v1/integrations/google/callback` | `not declared` | `query:code, query:state, query:error` | `-` | Google Callback |
| `POST` | `/api/v1/integrations/google/callback` | `HTTPBearer` | `-` | `application/json :: GoogleOAuthCompletionIn` | Complete Google Callback |
| `DELETE` | `/api/v1/integrations/google/connection` | `HTTPBearer` | `-` | `-` | Disconnect Google Drive |
| `GET` | `/api/v1/integrations/google/connection` | `HTTPBearer` | `-` | `-` | Get Google Connection |
| `GET` | `/api/v1/integrations/google/files` | `HTTPBearer` | `query:query, query:page_size, query:page_token` | `-` | List Google Drive Files |
| `GET` | `/api/v1/integrations/google/files/{file_id}/content` | `HTTPBearer` | `path:file_id*` | `-` | Get Google Drive File Content |
| `POST` | `/api/v1/integrations/google/upload/auth/url` | `HTTPBearer` | `-` | `application/json :: GoogleUploadOAuthStartIn` | Google Upload Auth Url |
| `POST` | `/api/v1/integrations/google/upload/callback` | `HTTPBearer` | `-` | `application/json :: GoogleUploadOAuthCompletionIn` | Complete Google Upload Oauth |
| `GET` | `/health` | `not declared` | `-` | `-` | Health |
| `DELETE` | `/k1/lex/analise-documentos/configuracoes/google-drive` | `HTTPBearer` | `-` | `-` | Delete Google Drive Config |
| `GET` | `/k1/lex/analise-documentos/configuracoes/google-drive` | `HTTPBearer` | `-` | `-` | Get Google Drive Config |
| `PUT` | `/k1/lex/analise-documentos/configuracoes/google-drive` | `HTTPBearer` | `-` | `application/json :: GoogleDriveCredentialIn` | Save Google Drive Config |
| `GET` | `/k1/lex/analise-documentos/configuracoes/google-drive/oauth/callback` | `not declared` | `query:code, query:state, query:error` | `-` | Google Drive Oauth Callback |
| `POST` | `/k1/lex/analise-documentos/configuracoes/google-drive/oauth/concluir` | `HTTPBearer` | `-` | `application/json` | Complete Google Drive Oauth |
| `POST` | `/k1/lex/analise-documentos/configuracoes/google-drive/oauth/iniciar` | `HTTPBearer` | `-` | `-` | Start Google Drive Oauth |
| `POST` | `/k1/lex/analise-documentos/configuracoes/google-drive/testar` | `HTTPBearer` | `-` | `-` | Test Google Drive Config |
| `GET` | `/k1/lex/analise-documentos/conversas` | `HTTPBearer` | `-` | `-` | List Conversations |
| `POST` | `/k1/lex/analise-documentos/conversas` | `HTTPBearer` | `-` | `-` | Create Conversation |
| `DELETE` | `/k1/lex/analise-documentos/conversas/{conversation_id}` | `HTTPBearer` | `path:conversation_id*` | `-` | Delete Conversation |
| `GET` | `/k1/lex/analise-documentos/conversas/{conversation_id}` | `HTTPBearer` | `path:conversation_id*` | `-` | Get Conversation |
| `POST` | `/k1/lex/analise-documentos/conversas/{conversation_id}/documentos` | `HTTPBearer` | `path:conversation_id*` | `multipart/form-data :: Body_upload_document_k1_lex_analise_documentos_conversas__conversation_id__documentos_post` | Upload Document |
| `DELETE` | `/k1/lex/analise-documentos/conversas/{conversation_id}/documentos/{document_id}` | `HTTPBearer` | `path:conversation_id*, path:document_id*` | `-` | Delete Document |
| `POST` | `/k1/lex/analise-documentos/conversas/{conversation_id}/mensagens` | `HTTPBearer` | `path:conversation_id*` | `application/json :: MessageIn` | Send Message |
| `GET` | `/k1/lex/documentos` | `HTTPBearer` | `-` | `-` | List Docs |
| `POST` | `/k1/lex/documentos` | `HTTPBearer` | `-` | `application/json :: DocumentoIn` | Create Doc |
| `POST` | `/k1/lex/documentos/by-processo` | `HTTPBearer` | `-` | `application/json :: DocumentoByProcessoIn` | By Processo |
| `POST` | `/k1/lex/documentos/delete` | `HTTPBearer` | `-` | `application/json :: DocumentoDeleteIn` | Delete Doc |
| `POST` | `/k1/lex/documentos/get` | `HTTPBearer` | `-` | `application/json :: DocumentoGetIn` | Get Doc |
| `POST` | `/k1/lex/documentos/update` | `HTTPBearer` | `-` | `application/json :: DocumentoUpdate` | Update Doc |
| `GET` | `/v1/lex/documentos` | `HTTPBearer` | `-` | `-` | List Docs |
| `POST` | `/v1/lex/documentos` | `HTTPBearer` | `-` | `application/json :: DocumentoIn` | Create Doc |
| `POST` | `/v1/lex/documentos/by-processo` | `HTTPBearer` | `-` | `application/json :: DocumentoByProcessoIn` | By Processo |
| `POST` | `/v1/lex/documentos/delete` | `HTTPBearer` | `-` | `application/json :: DocumentoDeleteIn` | Delete Doc |
| `POST` | `/v1/lex/documentos/get` | `HTTPBearer` | `-` | `application/json :: DocumentoGetIn` | Get Doc |
| `POST` | `/v1/lex/documentos/update` | `HTTPBearer` | `-` | `application/json :: DocumentoUpdate` | Update Doc |

### `svc-escritorios` - 8 paths, 9 operations

| Method | Path | Declared security | Parameters | Request body | Operation |
|---|---|---|---|---|---|
| `GET` | `/health` | `not declared` | `-` | `-` | Health |
| `GET` | `/v1/lex/escritorios` | `HTTPBearer` | `-` | `-` | List Escritorios |
| `POST` | `/v1/lex/escritorios` | `HTTPBearer` | `-` | `application/json :: EscritorioIn` | Create Escritorio |
| `POST` | `/v1/lex/escritorios/associar-codigo` | `HTTPBearer` | `-` | `application/json :: AssociarCodigoIn` | Associar Por Codigo |
| `POST` | `/v1/lex/escritorios/associar-membro` | `HTTPBearer` | `-` | `application/json :: MembroIn` | Associar Membro |
| `POST` | `/v1/lex/escritorios/criar-acesso` | `HTTPBearer` | `-` | `application/json :: CriarAcessoIn` | Create Escritorio Access |
| `POST` | `/v1/lex/escritorios/delete` | `HTTPBearer` | `-` | `application/json :: EscritorioDeleteIn` | Delete Escritorio |
| `POST` | `/v1/lex/escritorios/get` | `HTTPBearer` | `-` | `application/json :: EscritorioGetIn` | Get Escritorio |
| `POST` | `/v1/lex/escritorios/update` | `HTTPBearer` | `-` | `application/json :: EscritorioUpdate` | Update Escritorio |

### `svc-financeiro` - 11 paths, 13 operations

| Method | Path | Declared security | Parameters | Request body | Operation |
|---|---|---|---|---|---|
| `GET` | `/health` | `not declared` | `-` | `-` | Health |
| `GET` | `/k1/lex/financeiro` | `HTTPBearer` | `-` | `-` | List Honorarios |
| `POST` | `/k1/lex/financeiro` | `HTTPBearer` | `-` | `application/json :: HonorarioIn` | Create Honorario |
| `GET` | `/k1/lex/financeiro/dashboard` | `HTTPBearer` | `-` | `-` | Dashboard |
| `POST` | `/k1/lex/financeiro/delete` | `HTTPBearer` | `-` | `application/json :: HonorarioDeleteIn` | Delete Honorario |
| `POST` | `/k1/lex/financeiro/get` | `HTTPBearer` | `-` | `application/json :: HonorarioGetIn` | Get Honorario |
| `POST` | `/k1/lex/financeiro/update` | `HTTPBearer` | `-` | `application/json :: HonorarioUpdate` | Update Honorario |
| `GET` | `/v1/lex/financeiro` | `HTTPBearer` | `-` | `-` | List Honorarios |
| `POST` | `/v1/lex/financeiro` | `HTTPBearer` | `-` | `application/json :: HonorarioIn` | Create Honorario |
| `GET` | `/v1/lex/financeiro/dashboard` | `HTTPBearer` | `-` | `-` | Dashboard |
| `POST` | `/v1/lex/financeiro/delete` | `HTTPBearer` | `-` | `application/json :: HonorarioDeleteIn` | Delete Honorario |
| `POST` | `/v1/lex/financeiro/get` | `HTTPBearer` | `-` | `application/json :: HonorarioGetIn` | Get Honorario |
| `POST` | `/v1/lex/financeiro/update` | `HTTPBearer` | `-` | `application/json :: HonorarioUpdate` | Update Honorario |

### `svc-integracoes` - 9 paths, 9 operations

| Method | Path | Declared security | Parameters | Request body | Operation |
|---|---|---|---|---|---|
| `POST` | `/api/v1/certidoes/cnd-estadual` | `HTTPBearer` | `header:Idempotency-Key` | `application/json :: CndEstadualIn` | Cnd Estadual |
| `POST` | `/api/v1/certidoes/consulta-ie` | `HTTPBearer` | `header:Idempotency-Key` | `application/json :: ConsultaIEIn` | Consulta Ie |
| `GET` | `/api/v1/certidoes/consultas/{consultation_id}` | `HTTPBearer` | `path:consultation_id*` | `-` | Consulta |
| `GET` | `/api/v1/certidoes/consultas/{consultation_id}/documento` | `HTTPBearer` | `path:consultation_id*` | `-` | Documento |
| `POST` | `/api/v1/certidoes/enriquecimento` | `HTTPBearer` | `header:Idempotency-Key` | `application/json :: EnriquecimentoIn` | Enriquecimento |
| `POST` | `/api/v1/certidoes/federais` | `HTTPBearer` | `header:Idempotency-Key` | `application/json :: CertidoesFederaisIn` | Certidoes Federais |
| `POST` | `/api/v1/certidoes/sigef` | `HTTPBearer` | `header:Idempotency-Key` | `application/json :: SigefIn` | Sigef |
| `GET` | `/api/v1/escavador/processos/{numero_cnj}` | `HTTPBearer` | `path:numero_cnj*` | `-` | Consultar Processo |
| `GET` | `/health` | `not declared` | `-` | `-` | Health |

### `svc-prazos` - 13 paths, 15 operations

| Method | Path | Declared security | Parameters | Request body | Operation |
|---|---|---|---|---|---|
| `GET` | `/health` | `not declared` | `-` | `-` | Health |
| `GET` | `/k1/lex/prazos` | `HTTPBearer` | `-` | `-` | List Prazos |
| `POST` | `/k1/lex/prazos` | `HTTPBearer` | `-` | `application/json :: PrazoIn` | Create Prazo |
| `POST` | `/k1/lex/prazos/by-processo` | `HTTPBearer` | `-` | `application/json :: PrazoByProcessoIn` | By Processo |
| `POST` | `/k1/lex/prazos/delete` | `HTTPBearer` | `-` | `application/json :: PrazoDeleteIn` | Delete Prazo |
| `POST` | `/k1/lex/prazos/get` | `HTTPBearer` | `-` | `application/json :: PrazoGetIn` | Get Prazo |
| `POST` | `/k1/lex/prazos/update` | `HTTPBearer` | `-` | `application/json :: PrazoUpdate` | Update Prazo |
| `POST` | `/k1/lex/prazos/vencendo` | `HTTPBearer` | `-` | `application/json :: PrazoVencendoIn` | Vencendo |
| `GET` | `/v1/lex/prazos` | `HTTPBearer` | `-` | `-` | List Prazos |
| `POST` | `/v1/lex/prazos` | `HTTPBearer` | `-` | `application/json :: PrazoIn` | Create Prazo |
| `POST` | `/v1/lex/prazos/by-processo` | `HTTPBearer` | `-` | `application/json :: PrazoByProcessoIn` | By Processo |
| `POST` | `/v1/lex/prazos/delete` | `HTTPBearer` | `-` | `application/json :: PrazoDeleteIn` | Delete Prazo |
| `POST` | `/v1/lex/prazos/get` | `HTTPBearer` | `-` | `application/json :: PrazoGetIn` | Get Prazo |
| `POST` | `/v1/lex/prazos/update` | `HTTPBearer` | `-` | `application/json :: PrazoUpdate` | Update Prazo |
| `POST` | `/v1/lex/prazos/vencendo` | `HTTPBearer` | `-` | `application/json :: PrazoVencendoIn` | Vencendo |

### `svc-processos` - 34 paths, 44 operations

| Method | Path | Declared security | Parameters | Request body | Operation |
|---|---|---|---|---|---|
| `GET` | `/health` | `not declared` | `-` | `-` | Health |
| `GET` | `/k1/lex/debug/status-completo` | `HTTPBearer` | `-` | `-` | Debug Status Completo |
| `GET` | `/k1/lex/debug/todas-fases` | `HTTPBearer` | `-` | `-` | Debug Todas Fases |
| `GET` | `/k1/lex/debug/todos-processos` | `HTTPBearer` | `-` | `-` | Debug Todos Processos |
| `GET` | `/k1/lex/processos` | `HTTPBearer` | `-` | `-` | List Processos |
| `POST` | `/k1/lex/processos` | `HTTPBearer` | `-` | `application/json :: ProcessoIn` | Create Processo |
| `GET` | `/k1/lex/processos-acompanhados` | `HTTPBearer` | `query:page, query:page_size, query:search, query:tribunal, query:fase, query:situacao` | `-` | List Processos |
| `POST` | `/k1/lex/processos-acompanhados/consultar` | `HTTPBearer` | `-` | `application/json :: ConsultaIn` | Consultar Processo |
| `GET` | `/k1/lex/processos-acompanhados/{processo_id}` | `HTTPBearer` | `path:processo_id*` | `-` | Get Processo |
| `POST` | `/k1/lex/processos-acompanhados/{processo_id}/atualizar` | `HTTPBearer` | `path:processo_id*` | `-` | Atualizar Processo |
| `GET` | `/k1/lex/processos-acompanhados/{processo_id}/historico` | `HTTPBearer` | `path:processo_id*` | `-` | Historico Processo |
| `POST` | `/k1/lex/processos/avancar-fase` | `HTTPBearer` | `-` | `application/json :: AvancarFaseIn` | Avancar Fase |
| `POST` | `/k1/lex/processos/delete` | `HTTPBearer` | `-` | `application/json :: ProcessoDeleteIn` | Delete Processo |
| `POST` | `/k1/lex/processos/get` | `HTTPBearer` | `-` | `application/json :: ProcessoGetIn` | Get Processo |
| `POST` | `/k1/lex/processos/update` | `HTTPBearer` | `-` | `application/json :: ProcessoUpdate` | Update Processo |
| `GET` | `/k1/lex/processos/{process_id}/clients` | `HTTPBearer` | `path:process_id*` | `-` | List Process Clients |
| `POST` | `/k1/lex/processos/{process_id}/clients` | `HTTPBearer` | `path:process_id*` | `application/json` | Save Process Clients |
| `DELETE` | `/k1/lex/processos/{process_id}/clients/{client_id}` | `HTTPBearer` | `path:process_id*, path:client_id*` | `-` | Unlink Process Client |
| `PATCH` | `/k1/lex/processos/{process_id}/clients/{client_id}` | `HTTPBearer` | `path:process_id*, path:client_id*` | `application/json :: ProcessoClienteUpdate` | Update Process Client |
| `GET` | `/k1/lex/processos/{process_id}/parties` | `HTTPBearer` | `path:process_id*` | `-` | List Process Parties |
| `POST` | `/k1/lex/processos/{process_id}/parties` | `HTTPBearer` | `path:process_id*` | `application/json :: ProcessoParteIn` | Add Process Party |
| `PUT` | `/k1/lex/processos/{process_id}/parties` | `HTTPBearer` | `path:process_id*` | `application/json :: ProcessoPartesReplaceIn` | Replace Process Parties |
| `GET` | `/k1/lex/processos/{processo_id}/debug-fases` | `HTTPBearer` | `path:processo_id*` | `-` | Debug Fases |
| `POST` | `/k1/lex/processos/{processo_id}/proximas-fases` | `HTTPBearer` | `path:processo_id*` | `-` | Proximas Fases |
| `GET` | `/v1/lex/processos` | `HTTPBearer` | `-` | `-` | List Processos |
| `POST` | `/v1/lex/processos` | `HTTPBearer` | `-` | `application/json :: ProcessoIn` | Create Processo |
| `GET` | `/v1/lex/processos-acompanhados` | `HTTPBearer` | `query:page, query:page_size, query:search, query:tribunal, query:fase, query:situacao` | `-` | List Processos |
| `POST` | `/v1/lex/processos-acompanhados/consultar` | `HTTPBearer` | `-` | `application/json :: ConsultaIn` | Consultar Processo |
| `GET` | `/v1/lex/processos-acompanhados/{processo_id}` | `HTTPBearer` | `path:processo_id*` | `-` | Get Processo |
| `POST` | `/v1/lex/processos-acompanhados/{processo_id}/atualizar` | `HTTPBearer` | `path:processo_id*` | `-` | Atualizar Processo |
| `GET` | `/v1/lex/processos-acompanhados/{processo_id}/historico` | `HTTPBearer` | `path:processo_id*` | `-` | Historico Processo |
| `POST` | `/v1/lex/processos/avancar-fase` | `HTTPBearer` | `-` | `application/json :: AvancarFaseIn` | Avancar Fase |
| `POST` | `/v1/lex/processos/delete` | `HTTPBearer` | `-` | `application/json :: ProcessoDeleteIn` | Delete Processo |
| `POST` | `/v1/lex/processos/get` | `HTTPBearer` | `-` | `application/json :: ProcessoGetIn` | Get Processo |
| `POST` | `/v1/lex/processos/update` | `HTTPBearer` | `-` | `application/json :: ProcessoUpdate` | Update Processo |
| `GET` | `/v1/lex/processos/{process_id}/clients` | `HTTPBearer` | `path:process_id*` | `-` | List Process Clients |
| `POST` | `/v1/lex/processos/{process_id}/clients` | `HTTPBearer` | `path:process_id*` | `application/json` | Save Process Clients |
| `DELETE` | `/v1/lex/processos/{process_id}/clients/{client_id}` | `HTTPBearer` | `path:process_id*, path:client_id*` | `-` | Unlink Process Client |
| `PATCH` | `/v1/lex/processos/{process_id}/clients/{client_id}` | `HTTPBearer` | `path:process_id*, path:client_id*` | `application/json :: ProcessoClienteUpdate` | Update Process Client |
| `GET` | `/v1/lex/processos/{process_id}/parties` | `HTTPBearer` | `path:process_id*` | `-` | List Process Parties |
| `POST` | `/v1/lex/processos/{process_id}/parties` | `HTTPBearer` | `path:process_id*` | `application/json :: ProcessoParteIn` | Add Process Party |
| `PUT` | `/v1/lex/processos/{process_id}/parties` | `HTTPBearer` | `path:process_id*` | `application/json :: ProcessoPartesReplaceIn` | Replace Process Parties |
| `GET` | `/v1/lex/processos/{processo_id}/debug-fases` | `HTTPBearer` | `path:processo_id*` | `-` | Debug Fases |
| `POST` | `/v1/lex/processos/{processo_id}/proximas-fases` | `HTTPBearer` | `path:processo_id*` | `-` | Proximas Fases |

### `svc-usuarios` - 14 paths, 19 operations

| Method | Path | Declared security | Parameters | Request body | Operation |
|---|---|---|---|---|---|
| `GET` | `/health` | `not declared` | `-` | `-` | Health |
| `GET` | `/k1/lex/usuarios` | `HTTPBearer` | `-` | `-` | List Usuarios |
| `GET` | `/v1/lex/usuarios` | `HTTPBearer` | `-` | `-` | List Usuarios |
| `POST` | `/v1/lex/usuarios` | `HTTPBearer` | `-` | `application/json :: UsuarioIn` | Create Usuario |
| `GET` | `/v1/lex/usuarios/chaves-publicas` | `HTTPBearer` | `-` | `-` | List My Public Keys |
| `POST` | `/v1/lex/usuarios/chaves-publicas` | `HTTPBearer` | `-` | `application/json :: ChavePublicaIn` | Save My Public Key |
| `DELETE` | `/v1/lex/usuarios/chaves-publicas/{key_id}` | `HTTPBearer` | `path:key_id*` | `-` | Delete My Public Key |
| `POST` | `/v1/lex/usuarios/chaves-publicas/{key_id}` | `HTTPBearer` | `path:key_id*` | `application/json :: ChavePublicaIn` | Update My Public Key |
| `POST` | `/v1/lex/usuarios/consultas/datajud` | `HTTPBearer` | `-` | `application/json :: ConsultaDataJudIn` | Consultar Processo Datajud |
| `POST` | `/v1/lex/usuarios/delete` | `HTTPBearer` | `-` | `application/json :: UsuarioDeleteIn` | Delete Usuario |
| `POST` | `/v1/lex/usuarios/get` | `HTTPBearer` | `-` | `application/json :: UsuarioGetIn` | Get Usuario |
| `POST` | `/v1/lex/usuarios/list` | `HTTPBearer` | `-` | `application/json :: UsuarioListIn` | List Usuarios Filtered |
| `GET` | `/v1/lex/usuarios/me` | `HTTPBearer` | `-` | `-` | Get Me |
| `GET` | `/v1/lex/usuarios/me/chaves-publicas` | `HTTPBearer` | `-` | `-` | List My Public Keys |
| `POST` | `/v1/lex/usuarios/me/chaves-publicas` | `HTTPBearer` | `-` | `application/json :: ChavePublicaIn` | Save My Public Key |
| `DELETE` | `/v1/lex/usuarios/me/chaves-publicas/{key_id}` | `HTTPBearer` | `path:key_id*` | `-` | Delete My Public Key |
| `POST` | `/v1/lex/usuarios/me/chaves-publicas/{key_id}` | `HTTPBearer` | `path:key_id*` | `application/json :: ChavePublicaIn` | Update My Public Key |
| `POST` | `/v1/lex/usuarios/modalidade` | `HTTPBearer` | `-` | `application/json :: ModalidadeIn` | Set Modalidade |
| `POST` | `/v1/lex/usuarios/update` | `HTTPBearer` | `-` | `application/json :: UsuarioUpdate` | Update Usuario |

## Static declarations for services missing OpenAPI

The Python AST lists route decorators, signature annotations, `Depends(...)` expressions, response-model declarations and status codes. This does not resolve Pydantic model fields, transitive dependency/auth semantics, gateway rewrites or runtime behavior. The routers are included by each main app without an additional prefix.

| Service | Method | Path | Handler parameters | Depends declarations | response_model | status_code | Source / handler |
|---|---|---|---|---|---|---|---|
| `svc-configuracoes` | `DELETE` | `/k1/lex/agentes/meus/{agente_id}` | `agente_id: str` | `Depends(get_db), Depends(verify_token)` | `-` | `204` | `api/routes/agent_routes.py / delete_my_agent` |
| `svc-configuracoes` | `DELETE` | `/k1/lex/agentes/{agente_id}` | `agente_id: str` | `Depends(get_db), Depends(require_admin)` | `-` | `204` | `api/routes/agent_routes.py / deletar_agente` |
| `svc-configuracoes` | `DELETE` | `/k1/lex/configuracoes/ia/minhas-chaves/{key_id}` | `key_id: str` | `Depends(get_db), Depends(verify_token)` | `-` | `204` | `api/routes/configuration_routes.py / delete_my_ia_key` |
| `svc-configuracoes` | `GET` | `/health` | `-` | `-` | `-` | `-` | `main.py / health` |
| `svc-configuracoes` | `GET` | `/k1/lex/agentes` | `-` | `Depends(get_db), Depends(require_admin)` | `-` | `-` | `api/routes/agent_routes.py / listar_agentes` |
| `svc-configuracoes` | `GET` | `/k1/lex/agentes/meus` | `-` | `Depends(get_db), Depends(verify_token)` | `-` | `-` | `api/routes/agent_routes.py / list_my_agents` |
| `svc-configuracoes` | `GET` | `/k1/lex/agentes/publicos` | `-` | `Depends(get_db), Depends(verify_token)` | `-` | `-` | `api/routes/agent_routes.py / listar_agentes_publicos` |
| `svc-configuracoes` | `GET` | `/k1/lex/agentes/{agente_id}` | `agente_id: str` | `Depends(get_db), Depends(verify_token)` | `-` | `-` | `api/routes/agent_routes.py / buscar_agente` |
| `svc-configuracoes` | `GET` | `/k1/lex/agentes/{agente_id}/drive-contexto` | `agente_id: str, prompt: str` | `Depends(get_db), Depends(verify_token)` | `-` | `-` | `api/routes/drive_routes.py / obter_drive_contexto` |
| `svc-configuracoes` | `GET` | `/k1/lex/configuracoes/cdn` | `-` | `Depends(get_db), Depends(require_admin)` | `-` | `-` | `api/routes/configuration_routes.py / get_cdn` |
| `svc-configuracoes` | `GET` | `/k1/lex/configuracoes/database` | `-` | `Depends(get_db), Depends(require_admin)` | `-` | `-` | `api/routes/configuration_routes.py / get_database` |
| `svc-configuracoes` | `GET` | `/k1/lex/configuracoes/database/env` | `-` | `Depends(require_admin)` | `-` | `-` | `api/routes/configuration_routes.py / get_database_env` |
| `svc-configuracoes` | `GET` | `/k1/lex/configuracoes/geral` | `-` | `Depends(get_db), Depends(require_admin)` | `-` | `-` | `api/routes/configuration_routes.py / get_geral` |
| `svc-configuracoes` | `GET` | `/k1/lex/configuracoes/ia` | `-` | `Depends(get_db), Depends(require_admin)` | `-` | `-` | `api/routes/configuration_routes.py / get_ia` |
| `svc-configuracoes` | `GET` | `/k1/lex/configuracoes/ia/ativa` | `-` | `Depends(get_db), Depends(verify_token)` | `-` | `-` | `api/routes/configuration_routes.py / get_ia_ativa` |
| `svc-configuracoes` | `GET` | `/k1/lex/configuracoes/ia/minhas-chaves` | `-` | `Depends(get_db), Depends(verify_token)` | `-` | `-` | `api/routes/configuration_routes.py / list_my_ia_keys` |
| `svc-configuracoes` | `GET` | `/k1/lex/configuracoes/ia/modelos` | `-` | `-` | `-` | `-` | `api/routes/configuration_routes.py / get_modelos_disponiveis` |
| `svc-configuracoes` | `GET` | `/k1/lex/configuracoes/ia/provedores` | `-` | `Depends(get_db), Depends(require_admin)` | `-` | `-` | `api/routes/configuration_routes.py / get_ia_provedores` |
| `svc-configuracoes` | `GET` | `/k1/lex/configuracoes/notificacoes` | `-` | `Depends(get_db), Depends(require_admin)` | `-` | `-` | `api/routes/configuration_routes.py / get_notificacoes` |
| `svc-configuracoes` | `GET` | `/k1/lex/configuracoes/seguranca` | `-` | `Depends(get_db), Depends(require_admin)` | `-` | `-` | `api/routes/configuration_routes.py / get_seguranca` |
| `svc-configuracoes` | `GET` | `/k1/lex/configuracoes/usuarios` | `-` | `Depends(get_db), Depends(require_admin)` | `-` | `-` | `api/routes/configuration_routes.py / get_usuarios` |
| `svc-configuracoes` | `GET` | `/k1/lex/drive-sources` | `-` | `Depends(get_db), Depends(require_admin)` | `-` | `-` | `api/routes/drive_routes.py / listar_drive_sources` |
| `svc-configuracoes` | `GET` | `/k1/lex/drive-sources/{source_id}/arquivos` | `source_id: str` | `Depends(get_db), Depends(verify_token)` | `-` | `-` | `api/routes/drive_routes.py / listar_arquivos_indexados` |
| `svc-configuracoes` | `GET` | `/k1/lex/ia/admin/politicas` | `-` | `Depends(get_db), Depends(require_admin)` | `-` | `-` | `api/routes/agent_routes.py / list_ai_plan_policies` |
| `svc-configuracoes` | `GET` | `/k1/lex/ia/admin/usuarios/{user_id}` | `user_id: str` | `Depends(get_db), Depends(require_admin)` | `-` | `-` | `api/routes/agent_routes.py / get_ai_user_policy` |
| `svc-configuracoes` | `GET` | `/k1/lex/ia/politica` | `-` | `Depends(get_db), Depends(verify_token)` | `-` | `-` | `api/routes/agent_routes.py / get_effective_ai_policy` |
| `svc-configuracoes` | `POST` | `/k1/lex/agentes` | `body: AgenteIACreate` | `Depends(get_db), Depends(require_admin)` | `-` | `201` | `api/routes/agent_routes.py / criar_agente` |
| `svc-configuracoes` | `POST` | `/k1/lex/agentes/meus` | `body: PersonalAgentIn` | `Depends(get_db), Depends(verify_token)` | `-` | `201` | `api/routes/agent_routes.py / create_my_agent` |
| `svc-configuracoes` | `POST` | `/k1/lex/configuracoes/cdn` | `body: CdnIn` | `Depends(get_db), Depends(require_admin)` | `-` | `-` | `api/routes/configuration_routes.py / save_cdn` |
| `svc-configuracoes` | `POST` | `/k1/lex/configuracoes/database` | `body: DatabaseIn` | `Depends(get_db), Depends(require_admin)` | `-` | `-` | `api/routes/configuration_routes.py / save_database` |
| `svc-configuracoes` | `POST` | `/k1/lex/configuracoes/geral` | `body: GeralIn` | `Depends(get_db), Depends(require_admin)` | `-` | `-` | `api/routes/configuration_routes.py / save_geral` |
| `svc-configuracoes` | `POST` | `/k1/lex/configuracoes/ia` | `body: IaIn` | `Depends(get_db), Depends(require_admin)` | `-` | `-` | `api/routes/configuration_routes.py / save_ia` |
| `svc-configuracoes` | `POST` | `/k1/lex/configuracoes/ia/chat` | `body: IaChatIn` | `Depends(get_db), Depends(verify_token)` | `-` | `-` | `api/routes/configuration_routes.py / chat_ia` |
| `svc-configuracoes` | `POST` | `/k1/lex/configuracoes/ia/minhas-chaves` | `body: UserApiKeyCreate` | `Depends(get_db), Depends(verify_token)` | `-` | `201` | `api/routes/configuration_routes.py / create_my_ia_key` |
| `svc-configuracoes` | `POST` | `/k1/lex/configuracoes/ia/provedor-ativo/{provider}` | `provider: str` | `Depends(get_db), Depends(require_admin)` | `-` | `-` | `api/routes/configuration_routes.py / set_ia_provedor_ativo` |
| `svc-configuracoes` | `POST` | `/k1/lex/configuracoes/ia/provedores/{provider}` | `provider: str, body: IaProviderIn` | `Depends(get_db), Depends(require_admin)` | `-` | `-` | `api/routes/configuration_routes.py / save_ia_provedor` |
| `svc-configuracoes` | `POST` | `/k1/lex/configuracoes/notificacoes` | `body: NotificacoesIn` | `Depends(get_db), Depends(require_admin)` | `-` | `-` | `api/routes/configuration_routes.py / save_notificacoes` |
| `svc-configuracoes` | `POST` | `/k1/lex/configuracoes/seguranca` | `body: SegurancaIn` | `Depends(get_db), Depends(require_admin)` | `-` | `-` | `api/routes/configuration_routes.py / save_seguranca` |
| `svc-configuracoes` | `POST` | `/k1/lex/configuracoes/usuarios` | `body: UsuariosIn` | `Depends(get_db), Depends(require_admin)` | `-` | `-` | `api/routes/configuration_routes.py / save_usuarios` |
| `svc-configuracoes` | `POST` | `/k1/lex/drive-sources` | `body: DriveSourceCreate` | `Depends(get_db), Depends(require_admin)` | `-` | `201` | `api/routes/drive_routes.py / criar_drive_source` |
| `svc-configuracoes` | `POST` | `/k1/lex/drive-sources/{source_id}/sincronizar` | `source_id: str` | `Depends(get_db), Depends(require_admin)` | `-` | `-` | `api/routes/drive_routes.py / sincronizar_drive_source` |
| `svc-configuracoes` | `PUT` | `/k1/lex/agentes/meus/{agente_id}` | `agente_id: str, body: PersonalAgentIn` | `Depends(get_db), Depends(verify_token)` | `-` | `-` | `api/routes/agent_routes.py / update_my_agent` |
| `svc-configuracoes` | `PUT` | `/k1/lex/agentes/{agente_id}` | `agente_id: str, body: AgenteIAUpdate` | `Depends(get_db), Depends(require_admin)` | `-` | `-` | `api/routes/agent_routes.py / atualizar_agente` |
| `svc-configuracoes` | `PUT` | `/k1/lex/configuracoes/ia/minhas-chaves/{key_id}` | `key_id: str, body: UserApiKeyUpdate` | `Depends(get_db), Depends(verify_token)` | `-` | `-` | `api/routes/configuration_routes.py / update_my_ia_key` |
| `svc-configuracoes` | `PUT` | `/k1/lex/drive-sources/{source_id}` | `source_id: str, body: DriveSourceUpdate` | `Depends(get_db), Depends(require_admin)` | `-` | `-` | `api/routes/drive_routes.py / atualizar_drive_source` |
| `svc-configuracoes` | `PUT` | `/k1/lex/ia/admin/politicas/{plan_key}` | `plan_key: str, body: AIPlanPolicyIn` | `Depends(get_db), Depends(require_admin)` | `-` | `-` | `api/routes/agent_routes.py / save_ai_plan_policy` |
| `svc-configuracoes` | `PUT` | `/k1/lex/ia/admin/usuarios/{user_id}` | `user_id: str, body: AIUserPolicyIn` | `Depends(get_db), Depends(require_admin)` | `-` | `-` | `api/routes/agent_routes.py / save_ai_user_policy` |
| `svc-repositorios` | `GET` | `/health` | `-` | `-` | `-` | `-` | `main.py / health` |
| `svc-repositorios` | `GET` | `/k1/lex/repositorios` | `-` | `Depends(get_db), Depends(verify_token)` | `-` | `-` | `api/routes/repository_routes.py / list_repositorios` |
| `svc-repositorios` | `GET` | `/k1/lex/repositorios/{repo_id}/arquivos` | `repo_id: str` | `Depends(get_db), Depends(verify_token)` | `-` | `-` | `api/routes/file_routes.py / list_arquivos` |
| `svc-repositorios` | `POST` | `/k1/lex/repositorios` | `body: RepositorioIn` | `Depends(get_db), Depends(verify_token)` | `-` | `201` | `api/routes/repository_routes.py / create_repositorio` |
| `svc-repositorios` | `POST` | `/k1/lex/repositorios/delete` | `body: RepositorioDeleteIn` | `Depends(get_db), Depends(verify_token)` | `-` | `-` | `api/routes/repository_routes.py / delete_repositorio` |
| `svc-repositorios` | `POST` | `/k1/lex/repositorios/get` | `body: RepositorioGetIn` | `Depends(get_db), Depends(verify_token)` | `-` | `-` | `api/routes/repository_routes.py / get_repositorio` |
| `svc-repositorios` | `POST` | `/k1/lex/repositorios/update` | `body: RepositorioUpdate` | `Depends(get_db), Depends(verify_token)` | `-` | `-` | `api/routes/repository_routes.py / update_repositorio` |
| `svc-repositorios` | `POST` | `/k1/lex/repositorios/{repo_id}/scan` | `repo_id: str` | `Depends(get_db), Depends(verify_token)` | `-` | `-` | `api/routes/file_routes.py / scan_repositorio` |
| `svc-repositorios` | `POST` | `/k1/lex/repositorios/{repo_id}/upload` | `repo_id: str, file: UploadFile` | `Depends(get_db), Depends(verify_token)` | `-` | `-` | `api/routes/file_routes.py / upload_arquivo` |

## Limits and remaining work

- Method/path declarations are listed for all 14 apps (OpenAPI for 12; AST-only for 2). AST-only entries include signature annotations and `Depends(...)` declarations but not resolved Pydantic schemas or authorization behavior.
- This artifact does not cross-reference every operation with the frontend, Compose/Nginx/Traefik prefixes and rewrites, or the active deployment profile. The consumer/gateway matrix remains incomplete.
- It does not compare security schemes with role/tenant dependencies or test authorization.
- OpenAPI is generated from code on disk and does not prove that these versions are deployed.
- This extraction does not close Gate 0; the compatibility matrix, isolated profile/runtime checks, and human reviews remain open in `RELEASE_CHECKLIST.md` and the audit roadmap.

## Central certificate route declarations checked for frontend crosswalk (2026-11-27)

The service inventory above does not include the central `app` compatibility application. Importing `app.main` with synthetic database/JWT environment values and enumerating routes without startup/lifespan confirmed `GET /api/v1/certificates/{request_id}/document` and `GET /api/v1/certificates/{request_id}/download`; `app.main` imports and includes `certificate_router` from `app/api/routes/certificate_routes.py`. No database or provider was contacted. This proves route registration in current source, not runtime reachability.