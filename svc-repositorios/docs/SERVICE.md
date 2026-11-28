# svc-repositorios

## Responsabilidade

Gerenciar repositórios de arquivos locais, CDN e Google Drive, indexar seus arquivos e receber uploads em repositórios locais. Os dados são isolados por tenant.

## Camadas

- API: `app/api/routes/` e `app/api/schemas/`
- Casos de uso: `app/application/use_cases/`
- Entidades: `app/domain/entities/`
- Persistência e integrações: `app/infrastructure/`
- Configuração: `app/core/`

## Componentes

- `repository_routes.py`: operações CRUD de repositórios.
- `file_routes.py`: listagem, scan e upload de arquivos.
- `repository_scanner.py`: leitura de diretórios, CDN e Google Drive.
- `repository_model.py`: modelos SQLAlchemy `Repositorio` e `Arquivo`.
- `session.py`: engine, sessões e dependência de banco.
- `repository_presenter.py`: conversão dos modelos para o formato da API.
- `main.py`: criação da aplicação, routers e health check.
- `main.py` na raiz mantém a entrada `uvicorn main:app` usada pelo Docker.

## Funcionalidades e rotas

- `GET /health`
- `GET /k1/lex/repositorios`
- `POST /k1/lex/repositorios` (criação, HTTP 201)
- `POST /k1/lex/repositorios/get`
- `POST /k1/lex/repositorios/update`
- `POST /k1/lex/repositorios/delete`
- `GET /k1/lex/repositorios/{repo_id}/arquivos`
- `POST /k1/lex/repositorios/{repo_id}/scan`
- `POST /k1/lex/repositorios/{repo_id}/upload`

## Dependências e configuração

- MySQL/PyMySQL e SQLAlchemy.
- JWT HS256 com `KEALEX_SECRET_KEY` ou `KEALEX_JWT_SECRET`.
- `KEALEX_DATABASE_URL` ou `KEALEX_DB_HOST`, `KEALEX_DB_NAME`, `KEALEX_DB_USER`, `KEALEX_DB_PASSWORD` e opcionalmente `KEALEX_DB_PORT`.
- `STORAGE_PATH` define o armazenamento de uploads (padrão `/tmp/repositorios`).
- `GDRIVE_TOKEN` permite consultar o Google Drive.

## Regras

- Todas as consultas de repositórios usam o `tenant_id` validado no JWT.
- Upload só é permitido para repositórios do tipo `local`.
- Repositórios CDN exigem `url`; locais exigem `caminhoLocal`; Google Drive exige `gdriveFolder`.
- Tabelas existentes não são alteradas por `create_all`; mudanças de schema exigem migração versionada.
- Não registrar tokens ou credenciais de banco nos logs.

## Testes

- Unitários: `tests/unit`.
- Integração: `tests/integration`.

Instale `requirements.txt` e rode da raiz do serviço:

```powershell
python -m unittest discover -s tests/unit -v
python -m unittest discover -s tests/integration -v
docker build -t svc-repositorios:teste .
```


## Acesso de clientes a reposit?rios jur?dicos
Os oito endpoints de reposit?rio e arquivos usam `repository_access_guard`, que retorna HTTP 403 para `role=cliente` enquanto n?o houver v?nculo verificado entre login e cadastro de cliente. Os demais pap?is mant?m o comportamento tenant-scoped preexistente, sem que esta mudan?a aprove o escopo mais amplo. A guarda ? resolvida antes da depend?ncia de banco de cada rota. Testes: `tests/unit/test_repository_authorization.py` valida os oito bindings e `tests/integration/test_app.py` valida o 403 sem DB da rota.


## Seguranca de upload local
Uploads do endpoint legado agora descartam separadores de caminho do nome original, armazenam bytes sob nome UUID opaco no `STORAGE_PATH`, leem em blocos e aplicam `MAX_UPLOAD_BYTES` (100 MiB por padrao). Arquivos vazios sao rejeitados; excesso retorna 413 e remove bytes parciais antes de qualquer escrita no banco. O tamanho e SHA-256 sao persistidos com os metadados. O destino resolvido e validado como filho do storage. Testes cobrem traversal, limite, limpeza, hash e nome opaco em diretoria temporaria.


## Verificacao antimalware fail-closed
Antes de gravar metadados, o upload envia os bytes staged ao ClamAV `clamd` usando `KEALEX_CLAMD_HOST`, `KEALEX_CLAMD_PORT` (3310) e `KEALEX_CLAMD_TIMEOUT_SECONDS` (120), os mesmos nomes de configuracao do `svc-arquivos`. Somente resposta `OK` libera persistencia; `FOUND` remove o staged e retorna 422; scanner ausente/erro/resposta ambigua remove o staged e retorna 503. Scanner roda fora do event loop. A configuracao padrao tem host vazio, entao upload permanece bloqueado ate configurar daemon privado. Testes de protocolo usam servidor TCP local simulado; daemon e runtime real nao foram verificados.

## Limite do protocolo ClamAV
O scanner rejeita `chunk_size` invalido antes de abrir a conexao: o valor deve ser inteiro positivo e caber no campo unsigned de 32 bits do protocolo INSTREAM. Isso evita enviar o terminador sem bytes quando o tamanho e zero. Os testes usam somente o helper de protocolo local; nao validam daemon ClamAV real.
