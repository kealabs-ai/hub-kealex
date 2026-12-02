# Segurança do svc-contratos

O serviço conserva o JWT HS256 existente (`sub`, `tenant_id`, `role`, `exp`). O guard retorna 401 para bearer ausente, inválido ou expirado, rejeita tokens pré-cadastro, valida tenant ativo e restringe papéis internos. O `request.state.auth` contém `userId`, `tenantId`, papel, permissões e metadados de rastreio. Ações de leitura e escrita usam `require_permission`; consultas de contratos, signatários, eventos e termos seguem filtradas pelo tenant do JWT.

O middleware propaga `X-Request-Id` e `X-Correlation-Id` e devolve ambos na resposta. O outbox/audit registra ator e correlação sem credenciais. Rotinas internas podem usar `verify_internal_service_key` com `KEALEX_INTERNAL_SERVICE_KEY`, separado do JWT de usuário e de tokens externos de signatário. Não registrar token, documento ou PII em logs.
