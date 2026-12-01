# Integração — Calculadoras Jurídicas

## Prévia sem persistência

```http
POST /v1/lex/calculadoras/preview
Authorization: Bearer <JWT>
Content-Type: application/json
```

```json
{
  "tipo": "ATUALIZACAO_JUROS",
  "titulo": "Atualização até novembro/2026",
  "processo_id": "uuid-processo",
  "cliente_id": "uuid-cliente",
  "parametros": {
    "principal_centavos": 100000,
    "data_inicio": "2026-10-01",
    "data_referencia": "2026-11-30",
    "juros_modo": "simples",
    "competencias": [
      {"competencia": "2026-10", "indice_percentual": "0.40", "juros_percentual": "1.00"},
      {"competencia": "2026-11", "indice_percentual": "0.35", "juros_percentual": "1.00"}
    ]
  }
}
```

Resposta abreviada: `versao_motor`, `parametros_snapshot`, `tabela_snapshot`, e `resultado` com `principal_corrigido_centavos`, `juros_centavos`, `valor_centavos`, `premissas` e linhas por competência. Não existe taxa padrão: os percentuais são exemplos de entrada e precisam de fonte/validação do usuário.

## Salvar memória

Envie o mesmo corpo para `POST /v1/lex/calculadoras/calculos` com `Idempotency-Key` único. Resposta:

```json
{
  "id": "uuid-memoria",
  "titulo": "Atualização até novembro/2026",
  "tipo": "ATUALIZACAO_JUROS",
  "processo_id": "uuid-processo",
  "cliente_id": "uuid-cliente",
      "versao_motor": "1.0.0",
  "valor_centavos": 102763,
  "snapshot_sha256": "sha256-do-snapshot-canonico",
  "parametros": {"tipo": "ATUALIZACAO_JUROS", "parametros": {}},
  "tabela_parametros": {"origem": "inline", "versao": null},
  "resultado": {"valor_centavos": 102763, "linhas": [], "premissas": []}
}
```

O valor de exemplo na resposta é ilustrativo; consumidores devem usar a resposta real. `GET /calculos`, `GET /calculos/{id}` e `GET /calculos?processo_id=...` são sempre filtrados pelo tenant do JWT.

## Consolidar memórias vinculadas

```http
POST /v1/lex/calculadoras/calculos/consolidar
Authorization: Bearer <JWT>
Idempotency-Key: liquidacao-processo-versao-1
Content-Type: application/json
```

```json
{
  "titulo": "Liquidação consolidada — processo 123",
  "memorias_ids": ["uuid-memoria-civel", "uuid-memoria-honorarios"],
  "processo_id": "uuid-processo",
  "cliente_id": "uuid-cliente"
}
```

A composição só aceita memórias do tenant, todas monetárias e ligadas ao mesmo processo/cliente. A resposta é outra memória versionada; cada linha contém `memoria_origem_id`, e o snapshot inclui hashes e entradas das memórias componentes. A soma não recalcula índices nem elimina possíveis duplicidades; a conferência de sobreposição é humana.

## Tabelas de parâmetros

`POST /v1/lex/calculadoras/parametros` recebe `{nome,tipo,vigencia_inicio,vigencia_fim,parametros,fonte}`. Cada publicação incrementa a versão no escopo tenant/nome/tipo. Informe percentuais como strings decimais, fonte verificável e vigência. As memórias guardam o conteúdo exato da versão usada.

## Ecossistema Kealex

- Processos & Clientes: a tela lista processos pelo hook existente; o serviço valida `processo_id` e `cliente_id` no banco/tenant e persiste o vínculo.
- Calendário de Prazos: para roteiro `PRAZOS_PROCESSUAIS`, o usuário pode enviar a data fatal para `POST /k1/lex/prazos` (`{processoId,titulo,descricao,dataVencimento}`). A ação é explícita e preserva a premissa/resumo da memória no campo descrição.
- Peças & Modelos: o frontend permite copiar o resumo e baixar snapshot JSON. Não altera documento jurídico automaticamente.
- Financeiro: em `HONORARIOS`, ação explícita cria um registro via `POST /k1/lex/financeiro` com processo, cliente, descrição, centavos e vencimento informado.
- Outbox: ao persistir memória, é gravado `calculation.memory.created` com chave idempotente no banco. O publisher/retry e consumidores por evento são etapa de evolução.
