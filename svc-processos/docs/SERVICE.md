# svc-processos

## Responsabilidade

Gerenciar processos jurídicos por tenant, incluindo vínculo com cliente/advogado, status e fases do fluxo processual.

## Camadas

- API: `app/api/routes/`, `app/api/schemas/` e `app/api/dependencies.py`
- Casos de uso: `app/application/use_cases/`
- Domínio: `app/domain/entities/`
- Persistência: `app/infrastructure/database/`
- Configuração: `app/core/config.py`

## Componentes

- `process_routes.py`: listagem e CRUD de processos.
- `process_client_routes.py`: pesquisa paginada e vínculos processuais de clientes e demais partes.
- `tracked_process_routes.py`: consulta, atualiza??o sob demanda e listagem paginada de processos acompanhados.
- `phase_routes.py`: avanço e consulta das próximas fases.
- `debug_routes.py`: endpoints de diagnóstico já existentes.
- `process_schema.py`: contratos Pydantic.
- `process_model.py`: modelos SQLAlchemy de processos, fases e cliente usados pelo serviço.
- `process_access.py`: consulta de processo no escopo de usuário/papel/tenant.
- `process_presenter.py`: enriquecimento com dados do cliente e serialização.
- `phase_queries.py`: composição determinística da resposta de próximas fases.

## Dependências

- MySQL/PyMySQL via `KEALEX_DATABASE_URL` ou `KEALEX_DB_*`.
- JWT HS256 via `KEALEX_SECRET_KEY` ou `KEALEX_JWT_SECRET`.
- Validação de JWT e do estado de acesso do tenant no MySQL em todas as rotas protegidas.
- Tabelas compartilhadas `clientes` e demais serviços consumidores de `processos`.

## Regras

- Operações de processo devem respeitar o tenant e as restrições por papel (`admin`, `advogado`, `cliente`).
- Advogados acessam processos vinculados à própria identidade; clientes acessam seus próprios processos.
- A criação exige cliente do tenant e gera as fases padrão existentes.
- O avanço atualiza status de fases e `fase_atual` do processo.
- Preserve tabelas, relacionamentos, status, caminhos `/k1/lex/processos` e seus aliases V1, alem das respostas atuais.
- Mudanças de schema compartilhado exigem migração versionada.
- Para adicionar vínculos cliente-processo ou demais partes, aplique `migrations/20261125_client_qualification_fields.sql` e depois `migrations/process_client_link.sql` antes da publicação.

## Restricao temporaria de perfil cliente

Embora o fluxo de produto preveja consulta de processos pelo cliente, as rotas atuais retornam 403 para `role=cliente` ate que exista uma associacao login-cliente segura e testada. A suite de autorizacao confirma esse bloqueio; nao remover a restricao sem implementar e validar o vinculo.

## Como alterar

- CRUD: `app/api/routes/process_routes.py`.
- Fases: `app/api/routes/phase_routes.py` e `app/application/use_cases/phase_queries.py`.
- Diagnóstico: `app/api/routes/debug_routes.py`.
- Contratos: `app/api/schemas/process_schema.py`.
- Acesso e apresentação: `app/application/use_cases/`.
- Modelos e sessão: `app/infrastructure/database/`.

## Testes e build

Use Python 3.12, conforme o Dockerfile. Após instalar `requirements.txt`, execute a partir da raiz do serviço:

```powershell
python -m unittest discover -s tests -v
docker build -t svc-processos:teste .
```

## Diagnostic endpoint authorization

The three aggregate diagnostic routes under `/k1/lex/debug` require the admin role and scope every process/phase query to the signed tenant. Per-process phase diagnostics remain guarded by the existing process owner/tenant scope. Diagnostic logs do not include process IDs or phase payloads.


## V1 process compatibility aliases
The frontend continues to use K1. The service now also registers `/v1/lex/processos` aliases for process CRUD, phase advance, client/party links and tracked-process operations. Both prefixes execute the same authorization and business handlers. Hostinger Nginx and production Traefik route both to this service; base Compose does not declare `svc-processos` and keeps only central K1 compatibility.
