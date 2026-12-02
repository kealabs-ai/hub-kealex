# Autenticação, autorização e contexto de requisição

## Compatibilidade do JWT

O login continua emitindo o mesmo JWT HS256 com `sub`, `tenant_id`, `role` e `exp`. Nenhuma claim foi adicionada e os formatos de request/response de login permanecem iguais. Guards gerais retornam HTTP 401 para bearer ausente, inválido ou expirado; token de pré-cadastro permanece restrito aos fluxos de cobrança.

## Contexto e isolamento

O guard valida assinatura e expiração, deriva `tenantId` exclusivamente de `tenant_id` assinado e preenche `request.state.auth` com `userId`, `tenantId`, `role`, permissões, IP, user-agent, request ID e correlation ID. Queries devem derivar o tenant deste contexto/claims validados, ignorando qualquer `tenant_id` do body ou query.

## Permissões e serviços internos

Use `require_permission("recurso:acao")` como dependência das rotas. A matriz inicial é derivada do papel legado e pode ser expandida por claims `permissions` assinadas sem alterar o formato atual de login. A UI usa o mesmo conceito apenas para esconder/mostrar ações; as rotas de backend permanecem a autoridade final.

Rotinas M2M devem usar `verify_internal_service_key`, configurado com `KEALEX_INTERNAL_SERVICE_KEY`, em uma dependência separada do JWT de usuário. Não reutilize o token pré-cadastro ou tokens de signatário externo como autenticação interna.

## Rastreabilidade

`RequestContextMiddleware` valida ou gera `X-Request-Id`, propaga `X-Correlation-Id` e retorna ambos nos headers de resposta. Contexto de auditoria/outbox deve registrar IDs de rastreio, ator e tenant sem incluir credenciais, conteúdo jurídico ou PII desnecessária.

O hub e os serviços `svc-contratos` e `svc-calculadoras` usam esta implementação base. A migração dos validadores próprios dos demais serviços deve preservar seus guards de tenant e seus fluxos específicos de webhook/checkout.
