from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

ENGINE_VERSION = "1.0.0"
CENT = Decimal("1")
SUPPORTED_TYPES = {"PRAZOS_PROCESSUAIS", "ATUALIZACAO_JUROS", "HONORARIOS", "LIQUIDACAO_CIVEL", "VERBAS_TRABALHISTAS"}


class CalculationInputError(ValueError):
    pass


def _decimal(value, field: str) -> Decimal:
    if isinstance(value, bool):
        raise CalculationInputError(f"Parâmetro inválido: {field}")
    try:
        number = Decimal(str(value))
        if not number.is_finite() or abs(number) > Decimal("1000000000"):
            raise CalculationInputError(f"Parâmetro fora do limite: {field}")
        return number
    except (InvalidOperation, TypeError, ValueError):
        raise CalculationInputError(f"Parâmetro inválido: {field}") from None


def _cents(value: Decimal) -> int:
    try:
        rounded = int(value.quantize(CENT, rounding=ROUND_HALF_UP))
    except InvalidOperation:
        raise CalculationInputError("Resultado decimal excede a precisão suportada") from None
    if abs(rounded) > 9_000_000_000_000_000_000:
        raise CalculationInputError("Resultado excede o limite de armazenamento")
    return rounded


def _date(value, field: str) -> date:
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise CalculationInputError(f"Data inválida: {field}; use AAAA-MM-DD") from None


def _positive_cents(value, field: str, allow_zero: bool = True) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0 or value > 9_000_000_000_000_000_000 or (not allow_zero and value == 0):
        raise CalculationInputError(f"{field} deve ser um valor inteiro em centavos não negativo")
    return value


def calculate(calculator_type: str, parameters: dict) -> dict:
    if calculator_type not in SUPPORTED_TYPES:
        raise CalculationInputError("Tipo de calculadora não suportado")
    if not isinstance(parameters, dict):
        raise CalculationInputError("parameters deve ser um objeto JSON")
    if calculator_type == "PRAZOS_PROCESSUAIS":
        return _calculate_deadline(parameters)
    if calculator_type == "ATUALIZACAO_JUROS":
        return _calculate_update(parameters)
    if calculator_type == "HONORARIOS":
        return _calculate_fees(parameters)
    return _calculate_rubrics(calculator_type, parameters)


def _calculate_deadline(params: dict) -> dict:
    start = _date(params.get("data_inicio"), "data_inicio")
    days = params.get("dias")
    if isinstance(days, bool) or not isinstance(days, int) or not 1 <= days <= 3650:
        raise CalculationInputError("dias deve ser um inteiro entre 1 e 3650")
    counting = params.get("contagem", "uteis")
    if not isinstance(counting, str) or counting not in {"uteis", "corridos"}:
        raise CalculationInputError("contagem deve ser 'uteis' ou 'corridos'")
    include_start = params.get("incluir_data_inicial", False)
    if not isinstance(include_start, bool):
        raise CalculationInputError("incluir_data_inicial deve ser booleano")
    holiday_map = {}
    holidays = params.get("feriados", [])
    if not isinstance(holidays, list):
        raise CalculationInputError("feriados deve ser uma lista de datas informadas")
    for item in holidays:
        if not isinstance(item, dict):
            raise CalculationInputError("Cada feriado deve ser um objeto com data e nome opcional")
        holiday_date = _date(item.get("data"), "feriados[].data")
        holiday_map[holiday_date] = item.get("nome", "Feriado/suspensão informado")
    lines, cursor, counted = [], start, 0
    if include_start:
        candidate = cursor
    else:
        candidate = cursor + timedelta(days=1)
    while counted < days:
        weekday = candidate.weekday() < 5
        holiday = candidate in holiday_map
        valid = counting == "corridos" or (weekday and not holiday)
        lines.append({"data": candidate.isoformat(), "situacao": "contado" if valid else "não contado", "motivo": None if valid else holiday_map.get(candidate, "fim de semana")})
        if valid:
            counted += 1
        candidate += timedelta(days=1)
        if len(lines) > 8000:
            raise CalculationInputError("Período excede o limite calculável")
    fatal = candidate - timedelta(days=1)
    return {"data_fatal": fatal.isoformat(), "dias_contados": days, "tipo_contagem": counting,
            "premissas": ["Data inicial excluída" if not include_start else "Data inicial incluída", "Feriados e suspensões considerados somente quando informados"],
            "linhas": lines, "valor_centavos": None}


def _calculate_update(params: dict) -> dict:
    principal = _positive_cents(params.get("principal_centavos"), "principal_centavos", allow_zero=False)
    start, reference = _date(params.get("data_inicio"), "data_inicio"), _date(params.get("data_referencia"), "data_referencia")
    if reference < start:
        raise CalculationInputError("data_referencia deve ser igual ou posterior a data_inicio")
    periods = params.get("competencias")
    if not isinstance(periods, list) or not periods:
        raise CalculationInputError("Informe competências com os percentuais aplicáveis")
    if len(periods) > 600 or any(not isinstance(item, dict) for item in periods):
        raise CalculationInputError("Informe até 600 competências em formato de objeto")
    mode = params.get("juros_modo", "simples")
    if not isinstance(mode, str) or mode not in {"simples", "compostos"}:
        raise CalculationInputError("juros_modo deve ser 'simples' ou 'compostos'")
    balance_principal, accrued_interest, lines, previous_month = Decimal(principal), Decimal(0), [], None
    for item in periods:
        month = item.get("competencia")
        try:
            period_date = date.fromisoformat(f"{month}-01")
        except (TypeError, ValueError):
            raise CalculationInputError("competencia deve usar AAAA-MM") from None
        if previous_month and period_date <= previous_month:
            raise CalculationInputError("competencias devem ser únicas e estar em ordem crescente")
        previous_month = period_date
        if "indice_percentual" not in item or "juros_percentual" not in item:
            raise CalculationInputError("Cada competência deve informar índice e juros, inclusive quando iguais a zero")
        index_rate = _decimal(item["indice_percentual"], "indice_percentual")
        interest_rate = _decimal(item["juros_percentual"], "juros_percentual")
        if index_rate <= -100 or interest_rate < 0:
            raise CalculationInputError("Índice deve ser maior que -100% e juros não podem ser negativos")
        before = _cents(balance_principal)
        balance_principal = (balance_principal * (Decimal(1) + index_rate / 100)).quantize(CENT, rounding=ROUND_HALF_UP)
        correction = _cents(balance_principal) - before
        interest_base = balance_principal + (accrued_interest if mode == "compostos" else Decimal(0))
        interest = (interest_base * interest_rate / 100).quantize(CENT, rounding=ROUND_HALF_UP)
        accrued_interest = (accrued_interest + interest).quantize(CENT, rounding=ROUND_HALF_UP)
        lines.append({"competencia": month, "principal_anterior_centavos": before,
                      "indice_percentual": str(index_rate), "correcao_centavos": correction,
                      "principal_corrigido_centavos": _cents(balance_principal),
                      "juros_percentual": str(interest_rate), "juros_periodo_centavos": _cents(interest),
                      "juros_acumulados_centavos": _cents(accrued_interest),
                      "total_competencia_centavos": _cents(balance_principal + accrued_interest)})
    month_index = start.year * 12 + start.month - 1
    end_index = reference.year * 12 + reference.month - 1
    if end_index - month_index + 1 > 600:
        raise CalculationInputError("Período de atualização excede 600 competências")
    expected_months = []
    for month_number in range(month_index, end_index + 1):
        year, month = divmod(month_number, 12)
        expected_months.append(f"{year:04d}-{month + 1:02d}")
    if [line["competencia"] for line in lines] != expected_months:
        raise CalculationInputError("Informe exatamente uma linha de taxas para cada competência entre as datas")
    total = _cents(balance_principal + accrued_interest)
    return {"data_inicio": start.isoformat(), "data_referencia": reference.isoformat(), "principal_centavos": principal,
            "principal_corrigido_centavos": _cents(balance_principal), "juros_centavos": _cents(accrued_interest),
            "valor_centavos": total, "juros_modo": mode, "arredondamento": "ROUND_HALF_UP a cada competência",
            "premissas": ["As taxas mensais informadas são aplicadas na ordem fornecida", "Juros simples calculados sobre o principal corrigido de cada competência" if mode == "simples" else "Juros compostos incorporam os juros acumulados à base"], "linhas": lines}


def _calculate_fees(params: dict) -> dict:
    base = _positive_cents(params.get("base_centavos"), "base_centavos")
    fixed = _positive_cents(params.get("valor_fixo_centavos", 0), "valor_fixo_centavos")
    deductions = _positive_cents(params.get("deducoes_centavos", 0), "deducoes_centavos")
    percent = _decimal(params.get("percentual", "0"), "percentual")
    fee_kind = params.get("tipo_honorario", "contratual")
    if not isinstance(fee_kind, str) or fee_kind not in {"contratual", "sucumbencial", "exito", "acordo"}:
        raise CalculationInputError("tipo_honorario inválido")
    if percent < 0 or percent > 100:
        raise CalculationInputError("percentual deve estar entre 0 e 100")
    variable = _cents(Decimal(base) * percent / 100)
    total = fixed + variable - deductions
    if total < 0:
        raise CalculationInputError("Deduções excedem o total dos honorários")
    if total > 9_000_000_000_000_000_000:
        raise CalculationInputError("Resultado excede o limite de armazenamento")
    return {"tipo_honorario": fee_kind, "base_centavos": base, "percentual": str(percent), "honorario_variavel_centavos": variable,
            "valor_fixo_centavos": fixed, "deducoes_centavos": deductions, "valor_centavos": total,
            "premissas": ["Percentual aplicado à base informada", "Custas, retenções e deduções somente são consideradas quando informadas"],
            "linhas": [{"descricao": "Base de cálculo", "valor_centavos": base}, {"descricao": f"Honorários {fee_kind} ({percent}%)", "valor_centavos": variable}, {"descricao": "Honorários fixos", "valor_centavos": fixed}, {"descricao": "Deduções informadas", "valor_centavos": -deductions}]}


def _calculate_rubrics(calculator_type: str, params: dict) -> dict:
    rubrics = params.get("rubricas")
    if not isinstance(rubrics, list) or not rubrics:
        raise CalculationInputError("Informe ao menos uma rubrica")
    if len(rubrics) > 2000:
        raise CalculationInputError("Informe no máximo 2.000 rubricas")
    lines, total = [], 0
    for rubric in rubrics:
        if not isinstance(rubric, dict):
            raise CalculationInputError("Cada rubrica deve ser um objeto")
        description = rubric.get("descricao")
        if not isinstance(description, str) or not description.strip() or len(description) > 180:
            raise CalculationInputError("Cada rubrica precisa de uma descrição de até 180 caracteres")
        competencies = rubric.get("competencias")
        if competencies is None:
            competencies = [rubric]
        if not isinstance(competencies, list) or not competencies:
            raise CalculationInputError("rubricas[].competencias deve ser uma lista não vazia")
        if len(lines) + len(competencies) > 4000:
            raise CalculationInputError("O cálculo excede o limite de 4.000 linhas de memória")
        for competency in competencies:
            if not isinstance(competency, dict):
                raise CalculationInputError("Cada competência de rubrica deve ser um objeto")
            month = competency.get("competencia")
            if month:
                try:
                    date.fromisoformat(f"{month}-01")
                except (TypeError, ValueError):
                    raise CalculationInputError("rubricas[].competencias[].competencia deve usar AAAA-MM") from None
            amount_value = competency.get("valor_centavos", rubric.get("valor_centavos"))
            amount = _positive_cents(amount_value, "rubricas[].competencias[].valor_centavos")
            quantity = _decimal(competency.get("quantidade", rubric.get("quantidade", "1")), "quantidade")
            factor = _decimal(competency.get("multiplicador", rubric.get("multiplicador", "1")), "multiplicador")
            if quantity < 0 or factor < 0:
                raise CalculationInputError("quantidade e multiplicador não podem ser negativos")
            subtotal = _cents(Decimal(amount) * quantity * factor)
            adjustments = competency.get("ajustes", rubric.get("ajustes", []))
            if not isinstance(adjustments, list) or any(not isinstance(item, dict) for item in adjustments):
                raise CalculationInputError("competência.ajustes deve ser uma lista de percentuais")
            current = Decimal(subtotal)
            for adjustment in adjustments:
                percentage = _decimal(adjustment.get("percentual"), "ajustes[].percentual")
                if percentage <= -100:
                    raise CalculationInputError("Percentual de ajuste deve ser maior que -100%")
                current = (current * (Decimal(1) + percentage / 100)).quantize(CENT, rounding=ROUND_HALF_UP)
            final = _cents(current)
            total += final
            if total > 9_000_000_000_000_000_000:
                raise CalculationInputError("Resultado excede o limite de armazenamento")
            line_description = competency.get("descricao", description)
            if not isinstance(line_description, str) or not line_description.strip() or len(line_description) > 180:
                raise CalculationInputError("Descrição da competência deve ter até 180 caracteres")
            line = {"descricao": line_description.strip(), "valor_base_centavos": amount,
                    "quantidade": str(quantity), "multiplicador": str(factor), "ajustes": adjustments,
                    "valor_final_centavos": final}
            if month:
                line["competencia"] = month
            lines.append(line)
    return {"valor_centavos": total, "rubricas_total": len(lines),
            "premissas": ["Rubricas, quantidades, multiplicadores e ajustes foram informados pelo usuário", "Não foram aplicadas regras legais automáticas de categoria ou reflexos"],
            "linhas": lines, "tipo": calculator_type}
