# Frontend to backend API crosswalk (static, R0)

**Scope:** Axios calls using the shared `api` client plus the known `activitiesApi` and `escritoriosApi` wrappers in frontend `src/`; compared by HTTP method and normalized path against the 14-service inventory and central OpenAPI generated from current source.

Generated from current frontend TypeScript with `node scripts/audit-frontend-api.mjs`: 175 source API call sites, 176 route variants, and 170 unique method/path pairs; no unresolved path expressions. The parser expands known API helper wrappers, finite conditional path literals, and dynamic values to `{}`. The route list is compared to service route declarations and the current central route source; profile routing, payloads and authorization are not validated.

## Unmatched or divergent frontend calls

The refreshed route list has a declared handler for each method/path pair. The two Hostinger gateway destination mismatches are recorded separately in `R0-gateway-route-crosswalk.md`.

## Matched frontend calls

| Method | Frontend path | Consumer locations |
|---|---|---|
| `DELETE` | `/k1/lex/agentes/{}` | `src/api/agentes.ts:10` |
| `DELETE` | `/k1/lex/agentes/meus/{}` | `src/api/agentes.ts:14` |
| `DELETE` | `/k1/lex/analise-documentos/configuracoes/google-drive` | `src/api/analiseDocumentos.ts:81` |
| `DELETE` | `/k1/lex/analise-documentos/conversas/{}` | `src/api/analiseDocumentos.ts:50` |
| `DELETE` | `/k1/lex/analise-documentos/conversas/{}/documentos/{}` | `src/api/analiseDocumentos.ts:57` |
| `DELETE` | `/k1/lex/configuracoes/ia/minhas-chaves/{}` | `src/api/configuracoes.ts:185` |
| `DELETE` | `/k1/lex/intimacoes/{}` | `src/hooks/useIntimacoes.ts:42` |
| `DELETE` | `/v1/lex/arquivos/{}` | `src/api/documentos.ts:38` |
| `DELETE` | `/v1/lex/usuarios/chaves-publicas/{}` | `src/api/usuarios.ts:50` |
| `GET` | `/api/v1/certificates/{}/document` | `src/pages/CertificatesPage.tsx:114` |
| `GET` | `/api/v1/certificates/{}/download` | `src/pages/CertificatesPage.tsx:114` |
| `GET` | `/api/v1/certificates/providers` | `src/pages/CertificatesPage.tsx:32` |
| `GET` | `/api/v1/certificates/providers/{}/availability` | `src/pages/CertificatesPage.tsx:33` |
| `GET` | `/api/v1/certificates/providers/{}/requirements` | `src/pages/CertificatesPage.tsx:34` |
| `GET` | `/api/v1/certificates/requests` | `src/pages/CertificatesPage.tsx:35` |
| `GET` | `/api/v1/escavador/processos/{}` | `src/api/escavador.ts:28` |
| `GET` | `/api/v1/integrations/google/auth/url` | `src/api/analiseDocumentos.ts:65` |
| `GET` | `/api/v1/integrations/google/connection` | `src/api/analiseDocumentos.ts:63` |
| `GET` | `/api/v1/integrations/google/files` | `src/api/analiseDocumentos.ts:73` |
| `GET` | `/api/v1/integrations/google/files/{}/content` | `src/api/analiseDocumentos.ts:75` |
| `GET` | `/k1/lex/activities` | `src/api/activities.ts:59` |
| `GET` | `/k1/lex/activities/columns` | `src/api/activities.ts:44` |
| `GET` | `/k1/lex/admin/config/env` | `src/api/configuracoes.ts:176` |
| `GET` | `/k1/lex/agentes` | `src/api/agentes.ts:5` |
| `GET` | `/k1/lex/agentes/{}` | `src/api/agentes.ts:7` |
| `GET` | `/k1/lex/agentes/meus` | `src/api/agentes.ts:11` |
| `GET` | `/k1/lex/agentes/publicos` | `src/api/agentes.ts:6` |
| `GET` | `/k1/lex/analise-documentos/configuracoes/google-drive` | `src/api/analiseDocumentos.ts:61` |
| `GET` | `/k1/lex/analise-documentos/conversas` | `src/api/analiseDocumentos.ts:47` |
| `GET` | `/k1/lex/analise-documentos/conversas/{}` | `src/api/analiseDocumentos.ts:48` |
| `GET` | `/k1/lex/audiencias` | `src/hooks/useIntimacoes.ts:53` |
| `GET` | `/k1/lex/auth/assinatura` | `src/api/assinatura.ts:160` |
| `GET` | `/k1/lex/auth/billing-profile` | `src/api/assinatura.ts:154` |
| `GET` | `/k1/lex/auth/billing-status` | `src/api/assinatura.ts:146`, `src/api/assinatura.ts:149` |
| `GET` | `/k1/lex/clientes/search` | `src/api/clientes.ts:6` |
| `GET` | `/k1/lex/cobrancas` | `src/api/cobrancas.ts:29` |
| `GET` | `/k1/lex/configuracoes/cdn` | `src/api/configuracoes.ts:171` |
| `GET` | `/k1/lex/configuracoes/database` | `src/api/configuracoes.ts:175` |
| `GET` | `/k1/lex/configuracoes/geral` | `src/api/configuracoes.ts:167` |
| `GET` | `/k1/lex/configuracoes/ia` | `src/api/configuracoes.ts:180` |
| `GET` | `/k1/lex/configuracoes/ia/ativa` | `src/api/configuracoes.ts:188` |
| `GET` | `/k1/lex/configuracoes/ia/minhas-chaves` | `src/api/configuracoes.ts:182` |
| `GET` | `/k1/lex/configuracoes/ia/modelos` | `src/api/configuracoes.ts:189` |
| `GET` | `/k1/lex/configuracoes/ia/provedores` | `src/api/configuracoes.ts:181` |
| `GET` | `/k1/lex/configuracoes/notificacoes` | `src/api/configuracoes.ts:208` |
| `GET` | `/k1/lex/configuracoes/seguranca` | `src/api/configuracoes.ts:204` |
| `GET` | `/k1/lex/configuracoes/usuarios` | `src/api/configuracoes.ts:200` |
| `GET` | `/k1/lex/documentos` | `src/api/documentos.ts:17` |
| `GET` | `/k1/lex/financeiro` | `src/api/financeiro.ts:5` |
| `GET` | `/k1/lex/financeiro/dashboard` | `src/api/financeiro.ts:6` |
| `GET` | `/k1/lex/gestao/dashboard` | `src/api/gestao.ts:14` |
| `GET` | `/k1/lex/ia/admin/politicas` | `src/api/aiPolicy.ts:28` |
| `GET` | `/k1/lex/ia/admin/usuarios/{}` | `src/api/aiPolicy.ts:30` |
| `GET` | `/k1/lex/ia/politica` | `src/api/aiPolicy.ts:27` |
| `GET` | `/k1/lex/intimacoes` | `src/hooks/useIntimacoes.ts:10` |
| `GET` | `/k1/lex/kea-store/carteira` | `src/api/keaCredits.ts:20` |
| `GET` | `/k1/lex/kea-store/recargas/{}` | `src/api/keaCredits.ts:23` |
| `GET` | `/k1/lex/prazos` | `src/api/prazos.ts:5` |
| `GET` | `/k1/lex/processos` | `src/api/processos.ts:8` |
| `GET` | `/k1/lex/processos-acompanhados` | `src/api/processosAcompanhados.ts:27` |
| `GET` | `/k1/lex/processos-acompanhados/{}/historico` | `src/api/processosAcompanhados.ts:30` |
| `GET` | `/k1/lex/processos/{}/clients` | `src/api/processos.ts:16` |
| `GET` | `/k1/lex/processos/{}/parties` | `src/api/processos.ts:18` |
| `GET` | `/k1/lex/usuarios` | `src/api/usuarios.ts:6` |
| `GET` | `/v1/lex/arquivos` | `src/api/documentos.ts:33` |
| `GET` | `/v1/lex/arquivos/{}` | `src/api/documentos.ts:35` |
| `GET` | `/v1/lex/clientes` | `src/api/clientes.ts:5` |
| `GET` | `/v1/lex/escritorios` | `src/api/escritorios.ts:26` |
| `GET` | `/v1/lex/usuarios/chaves-publicas` | `src/api/usuarios.ts:38` |
| `PATCH` | `/k1/lex/auth/billing-profile` | `src/api/assinatura.ts:157` |
| `PATCH` | `/k1/lex/intimacoes/{}` | `src/hooks/useIntimacoes.ts:31` |
| `POST` | `/api/v1/certificates/requests` | `src/pages/CertificatesPage.tsx:77` |
| `POST` | `/api/v1/certificates/requests/{}/continue` | `src/pages/CertificatesPage.tsx:54` |
| `POST` | `/api/v1/certificates/requests/{}/document` | `src/pages/CertificatesPage.tsx:107` |
| `POST` | `/api/v1/integrations/google/callback` | `src/api/analiseDocumentos.ts:69` |
| `POST` | `/api/v1/integrations/google/upload/auth/url` | `src/api/analiseDocumentos.ts:67` |
| `POST` | `/api/v1/integrations/google/upload/callback` | `src/api/analiseDocumentos.ts:71` |
| `POST` | `/k1/lex/activities` | `src/api/activities.ts:61` |
| `POST` | `/k1/lex/activities/columns` | `src/api/activities.ts:46` |
| `POST` | `/k1/lex/activities/columns/delete` | `src/api/activities.ts:57` |
| `POST` | `/k1/lex/activities/columns/update` | `src/api/activities.ts:51` |
| `POST` | `/k1/lex/activities/delete` | `src/api/activities.ts:71` |
| `POST` | `/k1/lex/activities/update` | `src/api/activities.ts:69` |
| `POST` | `/k1/lex/agentes` | `src/api/agentes.ts:8` |
| `POST` | `/k1/lex/agentes/meus` | `src/api/agentes.ts:12` |
| `POST` | `/k1/lex/analise-documentos/configuracoes/google-drive/testar` | `src/api/analiseDocumentos.ts:79` |
| `POST` | `/k1/lex/analise-documentos/conversas` | `src/api/analiseDocumentos.ts:49` |
| `POST` | `/k1/lex/analise-documentos/conversas/{}/documentos` | `src/api/analiseDocumentos.ts:54` |
| `POST` | `/k1/lex/analise-documentos/conversas/{}/mensagens` | `src/api/analiseDocumentos.ts:59` |
| `POST` | `/k1/lex/audiencias` | `src/hooks/useIntimacoes.ts:63` |
| `POST` | `/k1/lex/audiencias/delete` | `src/hooks/useIntimacoes.ts:85` |
| `POST` | `/k1/lex/audiencias/update` | `src/hooks/useIntimacoes.ts:74` |
| `POST` | `/k1/lex/auth/assinar` | `src/api/assinatura.ts:137` |
| `POST` | `/k1/lex/auth/assinar-pix` | `src/api/assinatura.ts:143` |
| `POST` | `/k1/lex/auth/assinatura/reativar` | `src/api/assinatura.ts:163` |
| `POST` | `/k1/lex/auth/criar-cliente-asaas` | `src/api/assinatura.ts:132` |
| `POST` | `/k1/lex/auth/login` | `src/api/auth.ts:6` |
| `POST` | `/k1/lex/auth/pre-register` | `src/api/assinatura.ts:129` |
| `POST` | `/k1/lex/auth/register` | `src/api/auth.ts:9` |
| `POST` | `/k1/lex/cobrancas` | `src/api/cobrancas.ts:32` |
| `POST` | `/k1/lex/cobrancas/cancelar` | `src/api/cobrancas.ts:42` |
| `POST` | `/k1/lex/cobrancas/get` | `src/api/cobrancas.ts:30` |
| `POST` | `/k1/lex/cobrancas/marcar-pago` | `src/api/cobrancas.ts:36` |
| `POST` | `/k1/lex/cobrancas/proxima-fase` | `src/api/cobrancas.ts:34` |
| `POST` | `/k1/lex/cobrancas/timeline` | `src/api/cobrancas.ts:44` |
| `POST` | `/k1/lex/configuracoes/cdn` | `src/api/configuracoes.ts:172` |
| `POST` | `/k1/lex/configuracoes/database` | `src/api/configuracoes.ts:177` |
| `POST` | `/k1/lex/configuracoes/geral` | `src/api/configuracoes.ts:168` |
| `POST` | `/k1/lex/configuracoes/ia` | `src/api/configuracoes.ts:197` |
| `POST` | `/k1/lex/configuracoes/ia/chat` | `src/api/ai.ts:62` |
| `POST` | `/k1/lex/configuracoes/ia/minhas-chaves` | `src/api/configuracoes.ts:183` |
| `POST` | `/k1/lex/configuracoes/ia/provedor-ativo/{}` | `src/api/configuracoes.ts:187` |
| `POST` | `/k1/lex/configuracoes/ia/provedores/{}` | `src/api/configuracoes.ts:186` |
| `POST` | `/k1/lex/configuracoes/notificacoes` | `src/api/configuracoes.ts:209` |
| `POST` | `/k1/lex/configuracoes/seguranca` | `src/api/configuracoes.ts:205` |
| `POST` | `/k1/lex/configuracoes/usuarios` | `src/api/configuracoes.ts:201` |
| `POST` | `/k1/lex/documentos` | `src/api/documentos.ts:22` |
| `POST` | `/k1/lex/documentos/by-processo` | `src/api/documentos.ts:19` |
| `POST` | `/k1/lex/documentos/delete` | `src/api/documentos.ts:53` |
| `POST` | `/k1/lex/documentos/get` | `src/api/documentos.ts:20`, `src/api/documentos.ts:45`, `src/api/documentos.ts:56` |
| `POST` | `/k1/lex/documentos/update` | `src/api/documentos.ts:41` |
| `POST` | `/k1/lex/financeiro` | `src/api/financeiro.ts:9` |
| `POST` | `/k1/lex/financeiro/delete` | `src/api/financeiro.ts:12` |
| `POST` | `/k1/lex/financeiro/get` | `src/api/financeiro.ts:7` |
| `POST` | `/k1/lex/financeiro/update` | `src/api/financeiro.ts:11` |
| `POST` | `/k1/lex/intimacoes` | `src/hooks/useIntimacoes.ts:20` |
| `POST` | `/k1/lex/kea-store/recargas` | `src/api/keaCredits.ts:22` |
| `POST` | `/k1/lex/prazos` | `src/api/prazos.ts:11` |
| `POST` | `/k1/lex/prazos/by-processo` | `src/api/prazos.ts:8` |
| `POST` | `/k1/lex/prazos/delete` | `src/api/prazos.ts:14` |
| `POST` | `/k1/lex/prazos/get` | `src/api/prazos.ts:9` |
| `POST` | `/k1/lex/prazos/update` | `src/api/prazos.ts:13` |
| `POST` | `/k1/lex/prazos/vencendo` | `src/api/prazos.ts:6` |
| `POST` | `/k1/lex/processos` | `src/api/processos.ts:12` |
| `POST` | `/k1/lex/processos-acompanhados/{}/atualizar` | `src/api/processosAcompanhados.ts:29` |
| `POST` | `/k1/lex/processos-acompanhados/consultar` | `src/api/processosAcompanhados.ts:28` |
| `POST` | `/k1/lex/processos/{}/clients` | `src/api/processos.ts:17` |
| `POST` | `/k1/lex/processos/{}/parties` | `src/api/processos.ts:19` |
| `POST` | `/k1/lex/processos/avancar-fase` | `src/api/processos.ts:22` |
| `POST` | `/k1/lex/processos/delete` | `src/api/processos.ts:15` |
| `POST` | `/k1/lex/processos/get` | `src/api/processos.ts:11` |
| `POST` | `/k1/lex/processos/update` | `src/api/processos.ts:14` |
| `POST` | `/v1/lex/arquivos` | `src/api/documentos.ts:26` |
| `POST` | `/v1/lex/clientes` | `src/api/clientes.ts:9` |
| `POST` | `/v1/lex/clientes/delete` | `src/api/clientes.ts:12` |
| `POST` | `/v1/lex/clientes/get` | `src/api/clientes.ts:7` |
| `POST` | `/v1/lex/clientes/update` | `src/api/clientes.ts:11` |
| `POST` | `/v1/lex/cobrancas/pagador` | `src/api/cobrancas.ts:40` |
| `POST` | `/v1/lex/cobrancas/pagamento` | `src/api/cobrancas.ts:38` |
| `POST` | `/v1/lex/escritorios` | `src/api/escritorios.ts:32` |
| `POST` | `/v1/lex/escritorios/associar-codigo` | `src/components/AppHeader.tsx:62`, `src/components/ModalidadeModal.tsx:46` |
| `POST` | `/v1/lex/escritorios/associar-membro` | `src/api/escritorios.ts:45` |
| `POST` | `/v1/lex/escritorios/criar-acesso` | `src/api/escritorios.ts:35` |
| `POST` | `/v1/lex/escritorios/delete` | `src/api/escritorios.ts:41` |
| `POST` | `/v1/lex/escritorios/get` | `src/api/escritorios.ts:29` |
| `POST` | `/v1/lex/escritorios/update` | `src/api/escritorios.ts:38` |
| `POST` | `/v1/lex/usuarios` | `src/api/usuarios.ts:12` |
| `POST` | `/v1/lex/usuarios/chaves-publicas` | `src/api/usuarios.ts:44` |
| `POST` | `/v1/lex/usuarios/chaves-publicas/{}` | `src/api/usuarios.ts:47` |
| `POST` | `/v1/lex/usuarios/consultas/datajud` | `src/api/usuarios.ts:41` |
| `POST` | `/v1/lex/usuarios/delete` | `src/api/usuarios.ts:27` |
| `POST` | `/v1/lex/usuarios/get` | `src/api/usuarios.ts:9` |
| `POST` | `/v1/lex/usuarios/modalidade` | `src/components/ModalidadeModal.tsx:49` |
| `POST` | `/v1/lex/usuarios/update` | `src/api/usuarios.ts:23`, `src/api/usuarios.ts:31`, `src/api/usuarios.ts:35` |
| `PUT` | `/k1/lex/agentes/{}` | `src/api/agentes.ts:9` |
| `PUT` | `/k1/lex/agentes/meus/{}` | `src/api/agentes.ts:13` |
| `PUT` | `/k1/lex/analise-documentos/configuracoes/google-drive` | `src/api/analiseDocumentos.ts:77` |
| `PUT` | `/k1/lex/configuracoes/ia/minhas-chaves/{}` | `src/api/configuracoes.ts:184` |
| `PUT` | `/k1/lex/ia/admin/politicas/{}` | `src/api/aiPolicy.ts:29` |
| `PUT` | `/k1/lex/ia/admin/usuarios/{}` | `src/api/aiPolicy.ts:31` |
