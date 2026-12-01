from app.domain.engines.calculation_engine import ENGINE_VERSION, calculate
from app.domain.engines.calculation_engine import CalculationInputError


def calculate_snapshot(calculator_type: str, parameters: dict, parameter_snapshot: dict | None = None) -> dict:
    return {
        "versao_motor": ENGINE_VERSION,
        "tipo": calculator_type,
        "parametros_snapshot": parameters,
        "tabela_snapshot": parameter_snapshot or {"origem": "parâmetros informados na memória"},
        "resultado": calculate(calculator_type, parameters),
    }


def consolidate_memories(memories: list) -> tuple[dict, dict, int]:
    if len(memories) < 2 or len(memories) > 20:
        raise CalculationInputError("Selecione entre 2 e 20 memórias para consolidar")
    total = 0
    lines = []
    source_snapshots = []
    for memory in memories:
        amount = memory.result_cents
        if isinstance(amount, bool) or not isinstance(amount, int):
            raise CalculationInputError("Memórias sem resultado monetário não podem ser consolidadas")
        total += amount
        if total > 9_000_000_000_000_000_000:
            raise CalculationInputError("Resultado consolidado excede o limite de armazenamento")
        source_snapshots.append({"id": memory.id, "tipo": memory.calculator_type,
                                 "versao_motor": memory.engine_version, "snapshot_sha256": memory.snapshot_sha256,
                                 "parametros": memory.input_snapshot, "tabela_parametros": memory.parameter_snapshot})
        original_lines = memory.result_snapshot.get("linhas", [])
        if original_lines:
            for source_line in original_lines:
                lines.append({"memoria_origem_id": memory.id, "tipo_origem": memory.calculator_type,
                              "linha_origem": source_line})
        else:
            lines.append({"memoria_origem_id": memory.id, "tipo_origem": memory.calculator_type,
                          "valor_centavos": amount})
    parameter_snapshot = {"origem": "consolidacao", "memorias": source_snapshots}
    result = {"valor_centavos": total, "memorias_ids": [memory.id for memory in memories],
              "premissas": ["Valores totais das memórias selecionadas foram somados sem recalcular suas fórmulas", "Verifique se as memórias não representam parcelas ou verbas duplicadas"],
              "linhas": lines}
    return result, parameter_snapshot, total
