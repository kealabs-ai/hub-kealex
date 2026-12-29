# Instruções do agente — svc-atendimento

- Leia `docs/knowledge.md` e `docs/SERVICE.md` antes de alterar o serviço.
- Mantenha os nomes de campos em camelCase na API, como o frontend espera.
- Preserve a validação de JWT, o tenant ativo e a restrição ao perfil `advogado` em todas as rotas.
- Não chame `Base.metadata.create_all()` nem altere o schema sem migração versionada revisada.
- Não registre tokens, corpos de requisição, SQL, URLs de banco ou dados pessoais (nome e telefone de clientes).
- Mantenha as falhas de banco sanitizadas (503 genérico).
- Atualize `SERVICE.md`, `knowledge.md`, o catálogo de arquitetura e o contrato da API quando rotas ou comportamento mudarem.
