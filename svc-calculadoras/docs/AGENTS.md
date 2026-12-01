# Diretrizes para agentes — svc-calculadoras

- Leia `knowledge.md`, `SERVICE.md` e `INTEGRATION.md` antes de alterar contratos ou regras de cálculo.
- Mantenha regras puras em `app/domain/engines`; rotas não implementam fórmulas.
- Use `Decimal` e inteiros em centavos; nunca `float` para valores monetários.
- Não embuta índices oficiais, calendário de feriados, juros legais ou regras de reflexos sem fonte/versionamento aprovados. Guarde o snapshot integral usado no cálculo.
- Toda consulta e escrita deve derivar tenant do JWT e validar processo/cliente no escopo.
- Alterações de schema precisam de migração versionada. Não use `create_all()` no startup.
- Adicione testes unitários determinísticos e atualize a documentação ao alterar fórmula ou API.
