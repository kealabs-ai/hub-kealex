# Base de conhecimento — svc-kea-rag

## Visão geral

Serviço FastAPI de retrieval para RAG jurídico. Recebe textos, divide em trechos, grava os trechos e vetores no Weaviate e responde buscas híbridas dentro do escopo do solicitante. O MySQL guarda o registro do documento e define o escopo. A geração de resposta com LLM não faz parte desta versão.

## Modelo de dados

- MySQL `rag_documentos`: id (também o `file_id` dos trechos), tenant, dono (`owner_user_id`), processo opcional, título, hash SHA-256 do conteúdo original, quantidade de trechos, modelo de embedding usado e data de criação (UTC).
- Weaviate `KeaDocumentChunk` (um tenant por `tenant_id`): conteúdo do trecho, `file_id`, posição, título e tipo MIME. Os vetores ficam no próprio Weaviate.

O hash identifica o conteúdo enviado sem armazenar o texto original. O texto dos trechos fica só no Weaviate. A coluna `processo_id` não tem chave estrangeira para evitar acoplamento de schema com `svc-processos`; a validação ocorre na aplicação.

## Decisões

- Decidido: a chave de embeddings é do serviço (`KEALEX_RAG_EMBEDDING_API_KEY`), não por tenant. Reuso das chaves de `svc-configuracoes` fica fora do escopo atual.
- Decidido: vetores e trechos ficam no Weaviate (multi-tenancy, busca híbrida). O MySQL continua sendo a fonte da verdade para escopo, permissão e citação. Substitui a versão anterior, que guardava vetores em JSON no MySQL e calculava similaridade em Python.
- Decidido: a busca só envia ao Weaviate os `file_id` que o MySQL autorizou para o solicitante. Nunca há busca sem tenant.
- Decidido: a versão fixada do cliente Weaviate é 4.9.6, por compatibilidade com `pydantic==2.7.1`.
- Em aberto: exposição no gateway. Hoje não há rota pública. Definir o prefixo público e o upstream antes de expor.
- Em aberto: extração de texto de arquivo e OCR. O serviço recebe texto. `rag_documentos` não guarda caminho, bucket ou URL do arquivo de origem; essa localização precisa ser definida antes da ingestão a partir de arquivos.
- Em aberto: geração de resposta com LLM.

## Fluxo de indexação

1. Valida papel (admin ou advogado) e, se houver, o processo no escopo.
2. Divide o texto em trechos com `KEALEX_RAG_CHUNK_MAX_CHARS` e `KEALEX_RAG_CHUNK_OVERLAP_CHARS`.
3. Calcula embeddings do lote inteiro. Falha retorna 502 e nada é gravado.
4. Grava os trechos no Weaviate no tenant do solicitante. Falha retorna 503.
5. Grava o registro no MySQL. Se o commit falhar, remove os trechos do Weaviate e retorna 503.

## Fluxo de busca

1. Valida papel e processo.
2. Lista no MySQL os documentos do escopo (tenant, papel e processo, até 1.000 mais recentes). Sem documentos, retorna vazio sem chamar nenhum provedor.
3. Calcula o embedding da pergunta.
4. Busca híbrida no tenant, filtrada pelos `file_id` do passo 2, com `KEALEX_RAG_HYBRID_ALPHA`.
5. Monta as citações com o título do MySQL e descarta trechos sem registro correspondente.

## Fluxo de remoção

1. Confere o escopo no MySQL.
2. Remove os trechos no Weaviate (idempotente).
3. Remove o registro no MySQL. Falha aqui retorna 503; repetir a chamada é seguro.

## Configuração

- Banco: `KEALEX_DATABASE_URL` ou `KEALEX_DB_HOST`, `KEALEX_DB_NAME`, `KEALEX_DB_USER`, `KEALEX_DB_PASSWORD` e `KEALEX_DB_PORT` opcional.
- JWT: `KEALEX_SECRET_KEY` ou `KEALEX_JWT_SECRET`.
- Weaviate: `KEALEX_WEAVIATE_HTTP_HOST`, `KEALEX_WEAVIATE_API_KEY` (obrigatórias), e as opcionais listadas em `docs/SERVICE.md`. Use o hostname interno do Easypanel, não a URL pública.
- Embeddings: `KEALEX_RAG_EMBEDDING_API_KEY` (obrigatória para indexar ou buscar), `KEALEX_RAG_EMBEDDING_BASE_URL`, `KEALEX_RAG_EMBEDDING_MODEL`. O padrão do modelo é `text-embedding-3-small`.
- CORS: `KEALEX_CORS_ALLOWED_ORIGINS`, lista explícita sem curinga.
