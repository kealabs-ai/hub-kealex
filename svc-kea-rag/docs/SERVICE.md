# svc-kea-rag

## Responsabilidade

Indexar documentos textuais por tenant e recuperar os trechos mais relevantes para uma pergunta (RAG: etapa de retrieval). Esta versão não gera resposta com LLM: a montagem do contexto e a geração ficam para uma etapa futura.

## Camadas

- API: `app/api/routes/`, `app/api/schemas/` e `app/api/dependencies.py`
- Casos de uso: `app/application/use_cases/` (divisão em trechos, escopo de processo e serviço de documentos)
- Domínio: `app/domain/limits.py` (limites da API) e `app/domain/vector_store.py` (contrato do armazenamento vetorial)
- Persistência (MySQL, fonte da verdade): `app/infrastructure/database/`
- Armazenamento vetorial (Weaviate): `app/infrastructure/vector/weaviate_store.py`
- Embeddings: `app/infrastructure/embeddings/openai_embeddings.py`
- Segurança: `app/infrastructure/security/tenant_access.py`
- Configuração: `app/core/config.py`

## Endpoints

Prefixos `/k1/lex/rag` e `/v1/lex/rag` executam os mesmos handlers.

- `POST /rag/documentos` (201): indexa `titulo`, `conteudo` e opcional `processoId`. Retorna `id`, `titulo`, `processoId`, `chunkCount`, `createdAt`.
- `GET /rag/documentos?processoId=&limite=`: lista documentos visíveis ao solicitante.
- `DELETE /rag/documentos/{id}` (204): remove os trechos no Weaviate e depois o registro no MySQL.
- `POST /rag/busca`: recebe `pergunta`, `processoId` opcional e `limite` (1 a 20). Retorna `resultados` com `documentoId`, `documentoTitulo`, `ordem`, `conteudo` e `score`.
- `GET /health`: `{"status":"healthy","service":"svc-kea-rag"}`. Não consulta o Weaviate.

## Regras

- Admin acessa todos os documentos do tenant. Advogado acessa apenas os documentos que enviou. Cliente recebe 403.
- `processoId` é validado no tenant e, para advogado, pelo responsável do processo (mesma regra de svc-processos).
- Conteúdo: título até 255 caracteres, conteúdo até 200.000 caracteres. Texto sem conteúdo indexável retorna 422 antes de chamar o provedor.
- Embeddings são calculados antes de qualquer escrita; falha do provedor retorna 502 e nada é gravado.
- O `tenant_id` vem sempre do token validado. Toda escrita e busca no Weaviate usa o tenant do solicitante.
- A busca nunca consulta o Weaviate sem antes listar, no MySQL, os documentos do escopo. Só esses `file_id` entram no filtro.
- Citação: `documentoTitulo` vem do MySQL, pelo `file_id`. Trecho cujo documento não existe mais no MySQL é descartado.

## Weaviate

- Collection `KeaDocumentChunk`, com multi-tenancy. Cada `tenant_id` do MySQL é um tenant do Weaviate com o mesmo nome. Tenant ausente é criado antes da escrita ou da busca.
- Propriedades: `content`, `file_id` (exato, sem tokenização por palavra), `chunk_index`, `title` e `mime_type`. O caminho do arquivo não fica no Weaviate.
- Vetores calculados pelo serviço (`vectorizer none`). O UUID do trecho é determinístico (`file_id` + `chunk_index`).
- Busca híbrida (BM25 + vetorial) com `KEALEX_RAG_HYBRID_ALPHA`: 0 usa só palavras exatas, 1 usa só similaridade semântica.
- Ordem de escrita: trechos no Weaviate, depois o registro no MySQL. Se o commit falhar, os trechos gravados são removidos. Na remoção, os trechos saem antes do registro: repetir a chamada é seguro.
- Readiness: na inicialização, o serviço consulta `/v1/.well-known/ready` e registra `rag.weaviate_ready` ou um erro claro. O serviço sobe mesmo sem Weaviate; as rotas de documentos e busca respondem 503 com mensagem genérica.
- Conexão: HTTP (porta 8080) e gRPC (porta 50051) pelo hostname interno, com API key. Nada é hardcoded.

## Dependências

- MySQL/PyMySQL via `KEALEX_DATABASE_URL` ou `KEALEX_DB_*`.
- JWT HS256 via `KEALEX_SECRET_KEY` ou `KEALEX_JWT_SECRET`, com validação do estado do tenant no MySQL.
- Weaviate: `KEALEX_WEAVIATE_HTTP_HOST` (obrigatório), `KEALEX_WEAVIATE_HTTP_PORT` (8080), `KEALEX_WEAVIATE_GRPC_HOST` (padrão: mesmo host HTTP), `KEALEX_WEAVIATE_GRPC_PORT` (50051), `KEALEX_WEAVIATE_API_KEY` (obrigatória), `KEALEX_WEAVIATE_SECURE` (false), `KEALEX_WEAVIATE_TIMEOUT_SECONDS` (30).
- Fragmentação: `KEALEX_RAG_CHUNK_MAX_CHARS` (1200) e `KEALEX_RAG_CHUNK_OVERLAP_CHARS` (150). Overlap precisa ser menor que o máximo. Mudar esses valores não reindexa documentos antigos.
- Busca: `KEALEX_RAG_HYBRID_ALPHA` (0.5), entre 0 e 1.
- Provedor de embeddings compatível com OpenAI: `KEALEX_RAG_EMBEDDING_API_KEY` (obrigatória), `KEALEX_RAG_EMBEDDING_BASE_URL` e `KEALEX_RAG_EMBEDDING_MODEL` (opcionais).
- Leitura das tabelas compartilhadas `processos` (escopo de processo).

## Versões fixadas

- `weaviate-client==4.9.6` com `httpx==0.27.0`. A série 4.10 em diante exige `pydantic>=2.8`, e o projeto fixa `pydantic==2.7.1`. Subir o pydantic exige ADR.

## Schema

`migrations/20261215_criar_tabelas_rag.sql` cria `rag_documentos`. Não há tabela de trechos no MySQL. Aplicar em banco isolado antes do deploy. O serviço não executa `create_all`.

## Limites conhecidos

- A busca considera até 1.000 documentos do escopo (os mais recentes). Acima disso, documentos mais antigos não entram na busca.
- Sem atualização de documento: a alteração é feita com remoção e nova indexação.
- Não há extração de texto de arquivo nem OCR: o cliente envia o texto. A leitura de localização de arquivo no MySQL (`svc-arquivos`) não existe nesta versão.
- Um crash entre a escrita no Weaviate e o commit no MySQL pode deixar trechos órfãos. Eles não aparecem na busca, pois o filtro parte do MySQL. Falta um job de limpeza.
- Rota pública no gateway não existe. O serviço está só na rede interna.

## Testes e build

Use Python 3.12, conforme o Dockerfile. A partir da raiz do serviço:

```powershell
python -W ignore -m unittest discover -s tests -t . -v
docker build -t svc-kea-rag:teste .
```

Os testes usam SQLite em memória e um armazenamento vetorial falso (`tests/fake_vector_store.py`). O adaptador do Weaviate é testado com cliente simulado, sem servidor. Nenhum banco compartilhado, nenhum Weaviate real e nenhum provedor pago são usados.
