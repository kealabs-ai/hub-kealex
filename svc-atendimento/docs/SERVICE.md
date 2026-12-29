# svc-atendimento

Microserviço FastAPI do módulo Atendimento: registro e listagem de atendimentos (conversas com clientes e prospects) feitos pelo advogado.

## Rotas

Aliases V1 e K1 equivalentes:

- `GET /v1/lex/atendimentos` e `GET /k1/lex/atendimentos`: lista os atendimentos do próprio usuário, do mais recente para o mais antigo (limite de 200).
- `POST /v1/lex/atendimentos` e `POST /k1/lex/atendimentos` (201): registra um atendimento.
- `GET /health`: liveness do processo (não verifica o banco).

Corpo de criação (campos em camelCase, como o restante da API):

```json
{ "nome": "Maria Silva", "telefone": "(11) 99999-1234", "horario": "2026-12-28T10:00:00Z", "descricao": "Assunto tratado" }
```

Resposta: `id`, `nome`, `telefone` (somente dígitos), `horario` (UTC com `Z`), `descricao`, `criadoEm` (UTC com `Z`).

## Regras de validação

- `nome`: 3 a 120 caracteres, sem espaços nas extremidades.
- `telefone`: 10 ou 11 dígitos após remover a máscara.
- `horario`: obrigatório com fuso (`Z` ou offset). Sem fuso, responde 422. Convertido para UTC antes de gravar.
- `descricao`: 5 a 2000 caracteres.

## Autorização e dados

Toda rota de negócio exige JWT HS256 válido, perfil interno da equipe (`admin`, `escritorio`, `advogado` ou `juridico`) e as regras de tenant ativo do módulo de autenticação compartilhado. As rotas deste serviço aceitam apenas o perfil `advogado` (outros perfis recebem 403). Leitura e escrita ficam restritas ao tenant e ao próprio usuário (`sub` do token).

A tabela `atendimentos` é própria deste serviço. A migração versionada está em `migrations/create_atendimentos.sql` e precisa ser revisada e aplicada antes do deploy. O serviço não executa `create_all`.

## Configuração e operação

Configure `KEALEX_SECRET_KEY` (ou `KEALEX_JWT_SECRET`) e `KEALEX_DB_HOST`, `KEALEX_DB_NAME`, `KEALEX_DB_USER`, `KEALEX_DB_PASSWORD` e `KEALEX_DB_PORT` (ou `KEALEX_DATABASE_URL`). `KEALEX_CORS_ALLOWED_ORIGINS` é uma lista explícita separada por vírgulas; curinga é recusado.

Falhas do SQLAlchemy são registradas apenas com tipo da exceção e metadados sanitizados; o cliente recebe 503 genérico.

## Roteamento

O gateway (`api-gateway/nginx.conf`) encaminha `/v1/lex/atendimentos` e `/k1/lex/atendimentos` para `svc-atendimento:8000`, sem reescrever a URI. Os perfis de Compose (`docker-compose.yml`, `docker-compose.prod.yml`, `docker-compose.hostinger.yml` e `docker-compose.nginx.yml`) declaram o serviço. Confirme o perfil efetivo e o schema em ambiente isolado antes de publicar.

## Testes

```
cd svc-atendimento
python -m unittest tests.unit.test_atendimento_routes
```

Os testes usam SQLite em memória e substituem a autenticação; não acessam banco compartilhado nem provedores externos.
