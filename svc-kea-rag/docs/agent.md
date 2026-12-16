# Instruções do agente — svc-kea-rag

- Leia `knowledge.md` e `SERVICE.md` antes de alterar o serviço.
- Separe API, schemas, casos de uso, domínio, persistência, embeddings e configuração dentro de `app/`.
- Mantenha o isolamento por tenant e por papel em toda leitura e escrita. Nunca confie em tenant enviado pelo cliente.
- Não registre conteúdo de documentos, chaves de provedor nem corpos de resposta de provedores nos logs.
- Não altere schema sem migração versionada; não use `create_all` no startup.
- Preserve o ponto de entrada raiz `main.py` para `uvicorn main:app`.
- Adicione testes para novas regras e atualize `SERVICE.md` quando contratos ou limites mudarem.
