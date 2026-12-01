# Conhecimento do svc-calculadoras

## Tipos e parâmetros

- `PRAZOS_PROCESSUAIS`: `data_inicio`, `dias`, `contagem` (`uteis`/`corridos`), `incluir_data_inicial` e lista explícita `feriados` `{data,nome}`.
- `ATUALIZACAO_JUROS`: principal em centavos, datas inicial/referência, modo simples/composto e exatamente uma competência ordenada `{competencia,indice_percentual,juros_percentual}` para cada mês do intervalo.
- `HONORARIOS`: tipo (contratual, sucumbencial, êxito ou acordo), base em centavos, percentual, valor fixo e deduções em centavos.
- `LIQUIDACAO_CIVEL` / `VERBAS_TRABALHISTAS`: rubricas explícitas com descrição, competências mensais opcionais, centavos, quantidade, multiplicador e ajustes percentuais.

## Regras

- A tabela de parâmetro opcional deve pertencer ao tenant, corresponder ao tipo e estar vigente na data de referência. O snapshot salvo inclui id, versão, fonte, vigência e conteúdo.
- A contagem padrão exclui a data inicial. Dias úteis excluem sábado, domingo e datas explicitamente fornecidas como feriado/suspensão.
- Atualização aplica percentuais mensais exatamente na ordem enviada, sem pro rata de dias. Principal corrigido e juros são arredondados a centavo por competência. Juros simples incidem sobre o principal corrigido da competência; compostos incluem juros acumulados na base.
- Os cinco roteiros retornam linhas e premissas. `valor_centavos` é nulo em contagem de prazo, que retorna `data_fatal`.
- A rota de consolidação soma memórias monetárias do mesmo processo/cliente e preserva a proveniência das linhas e snapshots. Ela não deduplica verbas ou calcula sobreposição automaticamente.
- A versão atual é `1.0.0`; altere-a quando uma mudança puder alterar resultados para entradas idênticas.
