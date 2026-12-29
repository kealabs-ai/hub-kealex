# svc-atendimento knowledge

- Módulo de frontend: `src/pages/AtendimentoPage.tsx` (modal "Nova conversa") e `src/hooks/useAtendimentos.ts`. Hoje o hook salva no `localStorage`; a integração com este serviço ainda não foi feita no frontend.
- Acesso no frontend: rotas `/atendimento`, `/atendimento/historico` e `/atendimento/mensagens`, restritas ao role `advogado` em `src/utils/roleAccess.ts`.
- Este serviço é dono da tabela `atendimentos` (migração própria em `migrations/`).
- Gateways devem encaminhar `/v1/lex/atendimentos` e `/k1/lex/atendimentos` sem reescrever a URI.
- Não assuma que um perfil de Compose está ativo apenas pelo repositório.
