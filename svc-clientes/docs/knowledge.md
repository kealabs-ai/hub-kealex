# Base de conhecimento — `svc-clientes`

## Visão geral

`svc-clientes` é uma API FastAPI para gerenciar clientes de um tenant e advogado. A aplicação está em `app/`; o `main.py` na raiz importa `app.main` para manter o comando Docker `uvicorn main:app`.

## Estrutura

| Caminho | Responsabilidade |
|---|---|
| `app/main.py` | Aplicação FastAPI, CORS, router, startup do banco e health check. |
| `app/api/routes/clientes_routes.py` | Endpoints de listagem, cadastro, consulta, atualização e exclusão. |
| `app/api/schemas/client_schema.py` | Schemas Pydantic de entrada. |
| `app/api/dependencies.py` | Validação JWT, entitlement atual do tenant no MySQL e autorização por papel. |
| `app/application/use_cases/client_presenter.py` | Conversão de modelo para resposta camelCase. |
| `app/infrastructure/database/models/client_model.py` | Modelo SQLAlchemy `Cliente`. |
| `app/infrastructure/database/session.py` | Engine, sessões e dependência `get_db`. |
| `app/infrastructure/security/jwt_provider.py` | Validação de token Bearer HS256. |
| `app/core/config.py` | Configuração de conexão MySQL e segredo JWT. |
| `tests/unit/`, `tests/integration/` | Testes com `unittest`. |
| `Dockerfile`, `requirements.txt` | Build do container e dependências fixadas. |

## Modelo e isolamento

A tabela `clientes` contém `tenant_id`, `advogado_id`, nome, e-mail, campos de contato e endereço, qualificação de pessoa física (RG, órgão expedidor, nacionalidade, estado civil, profissão e nascimento) e dados empresariais (razão social, nome fantasia, inscrições e representante legal). A migração `migrations/20261125_client_qualification_fields.sql` adiciona os novos campos opcionais sem alterar registros existentes.

Todas as consultas restringem por tenant. Quando o token pertence a um advogado, as consultas e alterações também filtram por `advogado_id` do token. Não confie em identificadores de escopo enviados pelo cliente.

## API

Prefixo: `/v1/lex/clientes`.

| Método | Rota | Ação |
|---|---|---|
| GET | `/v1/lex/clientes` | Lista clientes do escopo autorizado. |
| GET | `/v1/lex/clientes/search?q=&page=1&page_size=20` | Pesquisa clientes com paginação no escopo autorizado. |
| GET | `/v1/lex/clientes/cep/{cep}` | Consulta o ViaCEP e retorna CEP, endereço, cidade e UF. |
| POST | `/v1/lex/clientes` | Cria cliente; responde HTTP 201. |
| POST | `/v1/lex/clientes/get` | Consulta cliente por `id`. |
| POST | `/v1/lex/clientes/update` | Atualiza campos fornecidos. |
| POST | `/v1/lex/clientes/delete` | Exclui cliente por `id`. |
| GET | `/health` | Retorna status do serviço. |

O cadastro impede e-mail duplicado dentro do tenant. Respostas mantêm nomes camelCase (`tenantId`, `advogadoId`, `cpfCnpj`, `createdAt`, `updatedAt`) e incluem os campos de endereço. O formulário pode consultar o endpoint de CEP após 8 dígitos para preencher endereço, cidade e estado automaticamente.

## Autorização

- JWT Bearer é validado com HS256 e `KEALEX_SECRET_KEY` ou `KEALEX_JWT_SECRET`.
- Todas as rotas protegidas verificam o entitlement atual do tenant no MySQL antes da autorização por papel; falha de consulta não concede acesso.
- Papéis aceitos: `admin` e `advogado`.
- `admin` pode acessar clientes do tenant. `advogado` pode acessar apenas os clientes cujo `advogado_id` corresponde a `sub`.

## Configuração e inicialização

O serviço carrega `.env` por `python-dotenv`.

| Variável | Uso |
|---|---|
| `KEALEX_DB_HOST`, `KEALEX_DB_NAME`, `KEALEX_DB_USER`, `KEALEX_DB_PASSWORD` | Configuração do MySQL quando fornecidas em conjunto. |
| `KEALEX_DB_PORT` | Porta MySQL; padrão `3306`. |
| `KEALEX_DATABASE_URL` | URL SQLAlchemy alternativa. |
| `KEALEX_SECRET_KEY` ou `KEALEX_JWT_SECRET` | Segredo obrigatório para validar JWT. |

No startup, `Base.metadata.create_all(engine)` cria tabelas ausentes. Mudanças em tabelas existentes precisam de migração versionada. O `Dockerfile` usa Python 3.12 slim e inicia Uvicorn na porta 8000.

## Testes e build local

Use Python 3.12, alinhado ao container e às dependências fixadas. No PowerShell, a partir da raiz de `svc-clientes`:

```powershell
py -3.12 -m venv .venv312
.\.venv312\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m unittest discover -s tests/unit -v
python -m unittest discover -s tests/integration -v
docker build -t svc-clientes:teste .
docker image ls svc-clientes
```


## Cobertura de autorizacao isolada - 27/11/2026
`tests/unit/test_client_authorization.py` usa JWTs de teste e SQLite em memoria para validar escopo por tenant/advogado, limites de admin, papeis negados e derivacao do escopo de criacao a partir das claims. A suite unit passou 8/8 e integration 2/2 em Python 3.12. Isso nao valida MySQL compartilhado, gateway efetivo nem politicas de outros servicos.
