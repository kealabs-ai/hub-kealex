# svc-calculadoras

Motor determinístico para prazos processuais, atualização monetária/juros, honorários, liquidação cível e verbas trabalhistas parametrizadas. Entrada HTTP/persistência ficam em `app/api` e `app/infrastructure`; as fórmulas puras ficam em `app/domain/engines/calculation_engine.py`.

## Rotas

- `POST /v1/lex/calculadoras/preview` e alias K1: calcula sem persistir.
- `POST /v1/lex/calculadoras/calculos` e alias K1: calcula e persiste memória imutável; aceita `Idempotency-Key`.
- `POST /v1/lex/calculadoras/calculos/consolidar` e alias K1: soma de 2 a 20 memórias monetárias do mesmo processo/cliente, com origem de cada linha preservada.
- `GET /v1/lex/calculadoras/calculos[?processo_id=...]`: lista memórias do tenant.
- `GET /v1/lex/calculadoras/calculos/{id}`: detalhe tenant-scoped.
- `GET/POST /v1/lex/calculadoras/parametros`: consulta e cria versões de parâmetros por tenant/tipo/nome e vigência.
- `GET /health`.

Todos os endpoints de negócio exigem JWT de perfil interno ativo. `tenant_id` nunca vem do corpo. O cliente/processo selecionado é validado no tenant; advogado só acessa processo e cliente do próprio escopo.

## Precisão e limites declarados

Valores monetários são inteiros em centavos e percentuais entram como strings decimais para evitar conversão binária no motor. O arredondamento é `ROUND_HALF_UP` a cada competência. O motor não determina qual índice, juros ou regra trabalhista/cível deve ser aplicado: esses dados e a fonte são explícitos no request ou no snapshot de tabela versionada. A contagem de prazo exclui a data inicial por padrão e só considera feriados/suspensões enviados no request. Isso não substitui validação jurídica do calendário nem da tese de cálculo.

O roteiro cível/trabalhista soma rubricas, quantidades, multiplicadores e ajustes expressamente informados; não calcula reflexos legais implícitos. Cada memória armazena parâmetros de entrada, snapshot da tabela, resultado, versão do motor e SHA-256 canônico do snapshot.

## Persistência e eventos

`memorias_calculo`, `tabelas_parametros_calculo` e `eventos_outbox_calculo` são criadas pela migração `20261130_criar_tabelas_calculadoras.sql`. Não há `create_all()` no startup. A transação de salvamento grava memória e evento `calculation.memory.created`; a outbox está preparada para publisher assíncrono, ainda não incluído nesta entrega. Nenhuma migração é aplicada automaticamente.

## Executar

Configure `KEALEX_DB_*` (preferido) ou `KEALEX_DATABASE_URL`, `KEALEX_SECRET_KEY`/`KEALEX_JWT_SECRET`, instale `requirements.txt` e execute `uvicorn main:app`. Use Python 3.12. Testes unitários: `python -m unittest discover -s tests -v`.
