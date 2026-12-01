# svc-contratos

Microserviço FastAPI responsável pelo ciclo de vida de contratos, procurações, termos e aditivos. `tenant_id` vem exclusivamente do JWT validado; todas as leituras de contrato, signatários, modelos, auditoria e termos financeiros são filtradas pelo tenant. A aplicação não chama `create_all`; aplique a migração versionada em banco isolado após preflight.

## API inicial

- `GET /v1/lex/contratos`: lista documentos do tenant autenticado.
- `POST /v1/lex/contratos`: cria rascunho, signatários opcionais e termos financeiros; aceita `Idempotency-Key`.
- `POST /v1/lex/contratos/{id}/send`: valida signatários, bloqueia edição e grava evento/outbox `contract.sent`.
- `POST /v1/lex/contratos/{id}/versions`: cria versão apenas em rascunho.
- `GET /v1/lex/contratos/{id}/audit`: consulta trilha tenant-scoped.
- `GET /health`.

## Integração/eventos

Eventos são escritos na mesma transação em `eventos_outbox_contrato`; um worker deve publicar com retry e marcar `published_at`. `contract.signed` deve criar, na mesma transação, `financial.honorarium_schedule.requested`, com chave determinística `contract:{id}:financial:v{version}`. Consumidores deduplicam pelo `event_id`/chave. Não existe envio direto para fornecedor de assinatura neste primeiro incremento.

## Limites deste incremento

SHA-256 é calculado sobre o conteúdo UTF-8 do rascunho. Geração de PDF, carimbo de tempo, link/token público, autenticação forte, provedor ICP-Brasil, worker/outbox publisher e validação CRM síncrona ainda precisam ser implementados antes de assinatura com efeito jurídico. O audit trail é append-only por convenção da aplicação; restrição de UPDATE/DELETE deve ser aplicada ao usuário de banco na evolução operacional.

Configure `KEALEX_DATABASE_URL` ou `KEALEX_DB_*`, `KEALEX_JWT_SECRET` e `KEALEX_CORS_ALLOWED_ORIGINS`. Não registre conteúdo documental, credenciais ou tokens.

## Falhas de banco

Falhas SQLAlchemy retornam HTTP 503 com mensagem controlada. Os logs registram somente o tipo da exceção; não registrar texto de exceção, pois drivers podem incluir usuário e host do banco. Erros de autenticação MySQL ainda exigem corrigir as variáveis ou permissões do banco no ambiente implantado.

## Configuração da conexão

A seleção segue o `svc-processos`: quando `KEALEX_DB_HOST`, `KEALEX_DB_NAME`, `KEALEX_DB_USER` e `KEALEX_DB_PASSWORD` estão configurados, esses campos têm precedência e são montados com SQLAlchemy `URL.create`, que trata caracteres especiais com segurança. `KEALEX_DATABASE_URL` é usada como fallback. Tamanho do pool, overflow e timeout usam `KEALEX_DB_POOL_SIZE`, `KEALEX_DB_MAX_OVERFLOW` e `KEALEX_DB_POOL_TIMEOUT`.
