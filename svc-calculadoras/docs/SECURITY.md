# Segurança do svc-calculadoras

O serviço conserva o JWT HS256 existente (`sub`, `tenant_id`, `role`, `exp`). A dependência `verify_token` retorna 401 para bearer ausente, inválido ou expirado, rejeita tokens pré-cadastro e mantém a validação de tenant/plano. O `request.state.auth` contém `userId`, `tenantId`, papel, permissões e metadados de rastreio. `require_permission` protege leitura, execução e escrita de parâmetros. Toda consulta continua derivando `tenant_id` do payload validado.

O middleware propaga `X-Request-Id` e `X-Correlation-Id` e devolve ambos na resposta. Rotinas de serviço podem usar `verify_internal_service_key` com `KEALEX_INTERNAL_SERVICE_KEY`; essa chave é independente do JWT de usuário. CORS permite os headers de rastreio e M2M. Não registrar token, parâmetros jurídicos sensíveis ou corpo de cálculo.
