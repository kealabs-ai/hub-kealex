# app â€” API central Kealex

## Responsabilidade

Backend FastAPI central do hub Kealex. O mÃ³dulo atual agrega endpoints usados por vÃ¡rios domÃ­nios, como autenticaÃ§Ã£o e assinatura, processos, clientes, documentos, financeiro, prazos, audiÃªncias, intimaÃ§Ãµes, atividades, configuraÃ§Ãµes e recursos de IA.

## Camadas

- API: `app/api/routes/`, `app/api/schemas/` e `app/api/dependencies.py`.
- Casos de uso e presenters: `app/application/use_cases/`.
- Modelos de persistÃªncia: `app/infrastructure/database/models.py`.
- Banco e inicializaÃ§Ã£o: `app/infrastructure/database/session.py` e `initialize.py`.
- SeguranÃ§a: `app/infrastructure/security/`.
- ConfiguraÃ§Ã£o: `app/core/config.py`.
- `app/legacy_context.py` ainda reÃºne helpers compartilhados legados usados pelos routers; novas regras devem ir para sua camada correspondente.

O banco MySQL Ã© compartilhado com os microserviÃ§os `svc-*`. Os modelos representam tabelas jÃ¡ utilizadas pelo sistema; alteraÃ§Ãµes no schema precisam ser avaliadas junto aos consumidores e aplicadas por migraÃ§Ã£o versionada.

## Componentes

- `app/main.py`: composiÃ§Ã£o FastAPI, CORS e registro de routers.
- `app/api/routes/`: routers separados por domÃ­nio.
- `app/api/schemas/schemas.py`: contratos Pydantic existentes.
- `app/infrastructure/database/models.py`: enums e modelos SQLAlchemy.
- `app/infrastructure/security/jwt_provider.py`: emissÃ£o e verificaÃ§Ã£o de JWT.
- `app/api/dependencies.py`: autorizaÃ§Ã£o administrativa.
- IntegraÃ§Ãµes: Asaas, provedores de IA e APIs externas para modelos.

## Rotas

Os principais grupos de rotas estÃ£o em `app/api/routes/`:

- `/auth/*` e `/k1/lex/auth/*`
- `/k1/lex/processos*`, `/k1/lex/clientes*`, `/k1/lex/documentos*`
- `/k1/lex/financeiro*`, `/k1/lex/prazos*`, `/k1/lex/cobrancas*`
- `/k1/lex/audiencias*`, `/k1/lex/intimacoes*`, `/k1/lex/activities*`
- `/k1/lex/configuracoes/*`, `/k1/lex/ia/*`, `/k1/lex/agentes*`
- `/health` e `/k1/lex/health` são públicos e não revelam dados operacionais. `/debug/db-status` exige role admin e retorna somente conectado/erro, sem host, usuário, schema ou exceção do banco.

Os 102 handlers extraÃ­dos mantÃªm os decorators e aliases originais, incluindo caminhos sem prefixo e `/v1/lex/*`. Consulte os decorators para mÃ©todos e status HTTP exatos.

## Carteira KeaCredits

- `GET /k1/lex/kea-store/carteira`: saldo de KeaCredits da organizaÃ§Ã£o autenticada (`saldoKeaCredits`).
- `GET /k1/lex/kea-store/pacotes`: pacotes disponÃ­veis e preÃ§o em centavos.
- `POST /k1/lex/kea-store/recargas` com `Idempotency-Key` e `{ "packageId": "essencial|escritorio|pro" }`: cria uma cobranÃ§a PIX avulsa no Asaas e retorna QR Code/copia e cola.
- `GET /k1/lex/kea-store/recargas/{id}`: consulta situaÃ§Ã£o da recarga e o saldo atualizado.
- O saldo sÃ³ Ã© creditado ao receber `PAYMENT_RECEIVED` no webhook Asaas existente (`/k1/lex/auth/asaas-webhook`). Configure tambÃ©m os eventos de recebimento, estorno, vencimento e exclusÃ£o de cobranÃ§a.
- Execute `migrations/create_kea_credits.sql` antes de publicar o backend; `create_all()` nÃ£o altera bancos jÃ¡ existentes.
- Pacotes iniciais: 100 KeaCredits por R$ 10, 300 por R$ 30 e 600 por R$ 60. Ajuste esses valores no caso de uso e na interface antes de qualquer alteraÃ§Ã£o comercial.
- A consulta CND oficial reserva 10 crÃ©ditos antes da chamada ao Conecta; o lanÃ§amento Ã© confirmado quando a API responde. Falha de conexÃ£o devolve a reserva. Emissores via portal manual nÃ£o debitam crÃ©ditos.

## IntegraÃ§Ã£o FiscalAPI

A integraÃ§Ã£o FiscalAPI roda em svc-integracoes, publicada pelo gateway na rota /api/v1/certidoes. Habilite FISCALAPI_ENABLED=true e configure FISCALAPI_API_KEY no ambiente desse serviÃ§o. FISCALAPI_BASE_URL deve permanecer em HTTPS no host oficial api.fiscalapi.com.br; FISCALAPI_TIMEOUT aceita segundos de 1 a 120 (padrÃ£o 75). A API key nunca Ã© retornada ao cliente nem escrita em logs.

Todas as rotas exigem JWT, role autorizada e tenant autenticado. Cada POST tambÃ©m exige `Idempotency-Key`; reutilizar a chave com o mesmo corpo devolve a consulta armazenada, e reutilizÃ¡-la com outro corpo retorna 409 para evitar cobranÃ§a duplicada.

- `POST /api/v1/certidoes/consulta-ie`: `{ "uf": "SP", "cnpj": "11222333000181" }`; informe exatamente um entre `cpf`, `cnpj` e `ie`. A rota externa documentada Ã© `GET /api/consultar`, com uma UF por chamada e suporte Ã s 27 UFs.
- `POST /api/v1/certidoes/enriquecimento`: `{ "tipo": "cnpj", "cnpj": "11222333000181", "force_fresh": false }` ou `tipo: "simples_nacional"`. SÃ£o expostas somente as duas modalidades documentadas nesta integraÃ§Ã£o.
- `POST /api/v1/certidoes/cnd-estadual`: `{ "uf": "SP", "cnpj": "11222333000181" }` ou CPF; a API oficial exige CPF ou CNPJ e UF.
- `POST /api/v1/certidoes/federais`: `tipo` aceita `cndt`, `crf_fgts` e `cnd_federal`. A documentaÃ§Ã£o oficial confirma a rota RFB/PGFN individual por CNPJ; `emitir_nova` sÃ³ Ã© enviado para esse tipo.
- `POST /api/v1/certidoes/sigef`: informe exatamente um `cpf` ou `cnpj` do detentor.
- `GET /api/v1/certidoes/consultas/{id}` e `GET /api/v1/certidoes/consultas/{id}/documento`: consulta e baixa de resultado/PDF do prÃ³prio usuÃ¡rio e tenant.

As respostas POST seguem `{ success, data, metadata, error }`. A Ã¡rea `data` preserva os campos da FiscalAPI Ãºteis ao serviÃ§o; JSON de resultado e resposta original sem PDF sÃ£o cifrados em repouso e guardados para auditoria. PDFs tambÃ©m sÃ£o cifrados e baixados somente pela rota autenticada. Identificadores de entrada sÃ£o armazenados apenas mascarados e com hash HMAC. A operaÃ§Ã£o, usuÃ¡rio, tenant, fornecedor, status, identificador externo, horÃ¡rio e custo conhecido (nullable) ficam registrados. Nenhum custo Ã© assumido nem debitado em KeaCredits.

Execute `migrations/create_fiscalapi_consultas.sql` uma vez nos bancos existentes antes de publicar o backend. HTTP 404 Ã© apresentado como registro nÃ£o encontrado; credenciais/limite da conta do fornecedor viram erro 503 sanitizado, 429 preserva `Retry-After`, timeout retorna 504 e falha temporÃ¡ria do fornecedor retorna 503. Resultados 200 com `source_status` de erro ficam salvos como `FALHA_FONTE` sem repetir a consulta.

## Arquitetura desejada para alteraÃ§Ãµes futuras

- API: `app/api/routes/`, `app/api/schemas/` e `app/api/dependencies.py`.
- Casos de uso: `app/application/use_cases/` e portas em `app/application/ports/`.
- Entidades e regras: `app/domain/`.
- SQLAlchemy e integraÃ§Ãµes: `app/infrastructure/`.
- ConfiguraÃ§Ã£o compartilhada: `app/core/`.

Novas extraÃ§Ãµes devem preservar mÃ©todos, caminhos, aliases, autenticaÃ§Ã£o, schemas, respostas, tabelas e inicializaÃ§Ã£o. Migre gradualmente os helpers de `legacy_context.py` para casos de uso, dependÃªncias e infraestrutura.

## DependÃªncias

As versÃµes estÃ£o em `../requirements.txt` (arquivo `requirements.txt` na raiz do repositÃ³rio). Entre as principais estÃ£o FastAPI, Pydantic, SQLAlchemy, PyMySQL, python-jose, bcrypt, cryptography e clientes Google.

## Testes

Os testes do backend central ficam atualmente em arquivos `test_*.py` na raiz do repositÃ³rio. HÃ¡ testes de processos, intimaÃ§Ãµes e chaves pÃºblicas. Preserve-os e acrescente cobertura direcionada Ã s rotas e regras extraÃ­das.

## ExecuÃ§Ã£o

O Dockerfile da raiz copia o pacote `app/` e inicia `uvicorn app.main:app --host 0.0.0.0 --port 8000`. Instale as dependÃªncias do `requirements.txt` na raiz antes da execuÃ§Ã£o local.
