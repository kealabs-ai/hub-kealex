# Base de conhecimento — svc-repositorios

## Visão geral

API FastAPI para gerenciar repositórios locais, CDN e Google Drive. O serviço indexa arquivos por scan e permite upload em repositórios locais. O isolamento é feito por `tenant_id` presente no JWT.

## Estrutura

- `app/main.py`: composição da aplicação e inicialização do schema existente.
- `app/api/routes/`: endpoints de repositórios e arquivos.
- `app/api/schemas/`: contratos Pydantic.
- `app/application/use_cases/`: apresentação de dados e scan de repositórios.
- `app/domain/entities/`: enums de tipo/status.
- `app/infrastructure/database/`: modelos SQLAlchemy e sessões.
- `app/api/dependencies.py`: validação JWT.
- `main.py`: compatibilidade com a inicialização atual do container.

## Persistência

O modelo `Repositorio` usa a tabela `repositorios`; `Arquivo` usa `arquivos`. Ambos armazenam `tenant_id`. O banco pode ser configurado pela URL SQLAlchemy ou pelas variáveis `KEALEX_DB_*`. `create_all()` cria tabelas ausentes, mas não migra tabelas existentes.

## Contratos

Os endpoints em `/k1/lex/repositorios` exigem Bearer JWT. As respostas mantêm os nomes camelCase existentes (`tenantId`, `caminhoLocal`, `gdriveFolder`, `createdAt`). O health check público retorna `{"status":"ok","service":"svc-repositorios"}`.

Tipos: `local`, `cdn`, `gdrive`. Status: `ativo`, `inativo`, `erro`. `GDRIVE_TOKEN` é necessário para scan autenticado do Google Drive. `STORAGE_PATH` define o destino do upload.

## Desenvolvimento

Dependências e versões estão em `requirements.txt`; a imagem usa Python 3.11. Configure banco e segredo JWT antes de iniciar. Execute os testes a partir da raiz do serviço com `python -m unittest discover -s tests -v`.


## Acesso de clientes a reposit?rios jur?dicos
Os oito endpoints de reposit?rio e arquivos usam `repository_access_guard`, que retorna HTTP 403 para `role=cliente` enquanto n?o houver v?nculo verificado entre login e cadastro de cliente. Os demais pap?is mant?m o comportamento tenant-scoped preexistente, sem que esta mudan?a aprove o escopo mais amplo. A guarda ? resolvida antes da depend?ncia de banco de cada rota. Testes: `tests/unit/test_repository_authorization.py` valida os oito bindings e `tests/integration/test_app.py` valida o 403 sem DB da rota.


## Seguranca de upload local
Uploads do endpoint legado agora descartam separadores de caminho do nome original, armazenam bytes sob nome UUID opaco no `STORAGE_PATH`, leem em blocos e aplicam `MAX_UPLOAD_BYTES` (100 MiB por padrao). Arquivos vazios sao rejeitados; excesso retorna 413 e remove bytes parciais antes de qualquer escrita no banco. O tamanho e SHA-256 sao persistidos com os metadados. O destino resolvido e validado como filho do storage. Testes cobrem traversal, limite, limpeza, hash e nome opaco em diretoria temporaria.


## Verificacao antimalware fail-closed
Antes de gravar metadados, o upload envia os bytes staged ao ClamAV `clamd` usando `KEALEX_CLAMD_HOST`, `KEALEX_CLAMD_PORT` (3310) e `KEALEX_CLAMD_TIMEOUT_SECONDS` (120), os mesmos nomes de configuracao do `svc-arquivos`. Somente resposta `OK` libera persistencia; `FOUND` remove o staged e retorna 422; scanner ausente/erro/resposta ambigua remove o staged e retorna 503. Scanner roda fora do event loop. A configuracao padrao tem host vazio, entao upload permanece bloqueado ate configurar daemon privado. Testes de protocolo usam servidor TCP local simulado; daemon e runtime real nao foram verificados.

## Limite do protocolo ClamAV
O scanner rejeita `chunk_size` invalido antes de abrir a conexao: o valor deve ser inteiro positivo e caber no campo unsigned de 32 bits do protocolo INSTREAM. Isso evita enviar o terminador sem bytes quando o tamanho e zero. Os testes usam somente o helper de protocolo local; nao validam daemon ClamAV real.
