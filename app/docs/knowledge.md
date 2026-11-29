# Base de conhecimento — app central Kealex

## Visão geral

`app/main.py` é a composição da API central FastAPI do hub Kealex. Os handlers estão em routers por domínio e o serviço compartilha o banco MySQL com os microserviços `svc-*`. Não confundir essa aplicação com um diretório `svc-app`: o código fica na pasta `app/` da raiz do repositório.

## Domínios e tabelas

O módulo declara modelos para tenants e usuários, clientes e processos, documentos e prazos, audiências e intimações, cobranças e histórico, atividades, configurações, agentes e políticas de IA, uso de tokens e chaves de API. Os nomes das tabelas são contratos compartilhados; não alterá-los sem migração e análise de compatibilidade.

## Autenticação e isolamento

- JWT assinado com HS256; segredo configurado por `KEALEX_JWT_SECRET` ou `KEALEX_SECRET_KEY`.
- A autenticação usa Bearer token.
- Rotas administrativas usam `_require_admin`.
- As operações devem aplicar o escopo do tenant derivado dos claims validados; não confiar em `tenant_id` fornecido no payload HTTP.
- Chaves pessoais de API são protegidas com Fernet e a configuração `KEALEX_API_KEYS_ENCRYPTION_KEY` ou derivação compatível do segredo JWT.

## Configuração

O banco aceita `KEALEX_DATABASE_URL` ou as variáveis `KEALEX_DB_HOST`, `KEALEX_DB_NAME`, `KEALEX_DB_USER`, `KEALEX_DB_PASSWORD` e `KEALEX_DB_PORT`. O token JWT expira conforme `KEALEX_JWT_EXPIRY_HOURS` (padrão atual: 8 horas). As integrações de IA usam variáveis `KEALEX_*_API_KEY`; cobrança usa credenciais Asaas configuradas no ambiente.

Nunca copiar valores reais de `.env` para documentação, testes ou logs. `create_all()` não migra tabelas existentes.

## KeaCredits e recargas

A carteira é por organização (`carteiras_keacreditos`) e mantém um razão auditável de alterações em `transacoes_keacreditos`. Execute `migrations/create_kea_credits.sql` nos bancos existentes. O saldo somente muda por operações autenticadas do backend ou pela confirmação idempotente do webhook Asaas; o navegador nunca informa o valor a creditar.

As recargas PIX usam o cliente Asaas já vinculado ao tenant. O pagamento precisa chegar ao evento `PAYMENT_RECEIVED` antes de liberar os créditos; `PAYMENT_CONFIRMED` não libera saldo. O webhook deve continuar autenticado pelo `asaas-access-token` configurado no serviço.

A tabela de custos por consulta fica em `app/application/use_cases/kea_credits.py`. Antes de habilitar um novo provedor, integre o débito/reserva ao caso de uso que faz a consulta e configure o custo em KeaCredits no backend; não aceite quantidade de créditos enviada pelo navegador.

## FiscalAPI

A integração FiscalAPI está isolada no microserviço svc-integracoes (svc-integracoes/app/infrastructure/fiscalapi_adapter.py, svc-integracoes/app/application/use_cases/fiscalapi_certificates.py e svc-integracoes/app/api/routes/fiscalapi_routes.py). O backend central não monta mais essas rotas. Configure FISCALAPI_ENABLED, FISCALAPI_BASE_URL, FISCALAPI_API_KEY, FISCALAPI_TIMEOUT e FISCALAPI_RATE_LIMIT_PER_MINUTE no ambiente do serviço, sem registrar a chave.

O histórico isolado por organização/usuário usa `consultas_fiscalapi` e PDFs cifrados em `documentos_fiscalapi`; a migration correspondente deve ser executada antes do deploy. POSTs exigem `Idempotency-Key`, sem retries automáticos ao fornecedor. O custo da assinatura depende do plano FiscalAPI e permanece nulo no histórico quando desconhecido; a integração não debita KeaCredits. Testes devem usar `httpx.MockTransport`, nunca consultar a API paga.

## Organização do código

- Composição FastAPI e CORS: `app/main.py`.
- Rotas agrupadas por domínio: `app/api/routes/`.
- Schemas: `app/api/schemas/schemas.py`.
- Casos de uso e presenters: `app/application/use_cases/`.
- Modelos SQLAlchemy: `app/infrastructure/database/models.py`.
- Sessões e startup do banco: `app/infrastructure/database/`.
- Configuração: `app/core/config.py`.
- JWT, hashing e dependências de autorização: `app/infrastructure/security/` e `app/api/dependencies.py`.
- `app/legacy_context.py` serve como ponte temporária para helpers compartilhados ainda não extraídos.

Ao continuar a extração, preserve os contratos existentes e atualize os testes correspondentes.

## Testes existentes

Os testes relevantes ficam na raiz do repositório: `test_processos.py`, `test_processos_fases.py`, `test_intimacoes.py` e `test_public_keys.py`. Consulte também os diretórios de testes dos microserviços; cada suíte deve ser executada no contexto do serviço que a mantém.

O Dockerfile da raiz carrega `app.main:app`; a execução local deve usar o mesmo import path e as dependências da raiz.

## Escopo do cliente ao serializar processos

O fallback central resolve `processos.cliente_id` com `tenant_id` igual ao processo. Para `advogado` e `juridico`, exige tambem `clientes.advogado_id` igual ao usuario autenticado. Lista, detalhe e atualizacao usam essa regra; referencias legadas inconsistentes nao devem serializar nome ou email de outro escopo.

## Privacidade de erros Asaas
As rotas centrais de pagador e assinatura PIX retornam erros controlados em falhas de cadastro, criacao de assinatura e QR Code; nao inclua `response.text` nem erros livres do provedor nas respostas. `tests/test_asaas_error_privacy.py` simula erros JSON e nao-JSON com CPF/token e confirma que o corpo do provedor nao e interpretado nem retornado. O teste nao conecta ao Asaas nem ao banco.

## Privacidade de erros de provedores de IA

Os adaptadores de `app/application/use_cases/ai_providers.py` preservam HTTP 502, mas retornam mensagens controladas sem o corpo de erro externo, que pode ecoar prompts, documentos juridicos ou credenciais. A regressao `tests/test_ai_provider_error_privacy.py` simula erros HTTP OpenAI e Anthropic e confirma que fragmentos sensiveis do corpo nao aparecem na resposta. Nenhuma chamada real a provedor e feita.
