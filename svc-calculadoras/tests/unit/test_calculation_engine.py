import unittest
from types import SimpleNamespace

from app.application.use_cases.calculator import consolidate_memories
from app.domain.engines.calculation_engine import CalculationInputError, calculate


class CalculationEngineTests(unittest.TestCase):
    def test_consolidation_sums_values_and_preserves_source_lines(self):
        memories = [
            SimpleNamespace(id="a", result_cents=12500, calculator_type="HONORARIOS", engine_version="1.0.0", snapshot_sha256="a" * 64, input_snapshot={}, parameter_snapshot={}, result_snapshot={"linhas": [{"valor_centavos": 12500}]}),
            SimpleNamespace(id="b", result_cents=27500, calculator_type="LIQUIDACAO_CIVEL", engine_version="1.0.0", snapshot_sha256="b" * 64, input_snapshot={}, parameter_snapshot={}, result_snapshot={"linhas": [{"valor_final_centavos": 27500}]}),
        ]
        result, snapshot, total = consolidate_memories(memories)
        self.assertEqual(total, 40000)
        self.assertEqual(result["valor_centavos"], 40000)
        self.assertEqual(result["linhas"][0]["memoria_origem_id"], "a")
        self.assertEqual(snapshot["memorias"][1]["snapshot_sha256"], "b" * 64)

    def test_business_deadline_skips_weekend_and_configured_holiday(self):
        result = calculate("PRAZOS_PROCESSUAIS", {
            "data_inicio": "2026-06-05", "dias": 2, "contagem": "uteis",
            "feriados": [{"data": "2026-06-08", "nome": "Suspensão informada"}],
        })
        self.assertEqual(result["data_fatal"], "2026-06-10")
        self.assertEqual(result["linhas"][0]["situacao"], "não contado")

    def test_calendar_day_count_excludes_start_date_by_default(self):
        result = calculate("PRAZOS_PROCESSUAIS", {"data_inicio": "2026-01-31", "dias": 1, "contagem": "corridos"})
        self.assertEqual(result["data_fatal"], "2026-02-01")

    def test_monthly_index_and_simple_interest_round_to_cents(self):
        result = calculate("ATUALIZACAO_JUROS", {
            "principal_centavos": 100000, "data_inicio": "2026-01-01", "data_referencia": "2026-01-31",
            "juros_modo": "simples", "competencias": [{"competencia": "2026-01", "indice_percentual": "10", "juros_percentual": "1"}],
        })
        self.assertEqual(result["principal_corrigido_centavos"], 110000)
        self.assertEqual(result["juros_centavos"], 1100)
        self.assertEqual(result["valor_centavos"], 111100)

    def test_compound_interest_uses_previous_accrued_interest(self):
        result = calculate("ATUALIZACAO_JUROS", {
            "principal_centavos": 10000, "data_inicio": "2026-01-01", "data_referencia": "2026-02-28",
            "juros_modo": "compostos", "competencias": [
                {"competencia": "2026-01", "indice_percentual": "0", "juros_percentual": "10"},
                {"competencia": "2026-02", "indice_percentual": "0", "juros_percentual": "10"},
            ],
        })
        self.assertEqual(result["valor_centavos"], 12100)

    def test_fee_half_cent_rounds_half_up(self):
        result = calculate("HONORARIOS", {"base_centavos": 10100, "percentual": "0.5"})
        self.assertEqual(result["honorario_variavel_centavos"], 51)

    def test_civil_and_labor_liquidations_sum_explicit_rubrics(self):
        for kind in ("LIQUIDACAO_CIVEL", "VERBAS_TRABALHISTAS"):
            result = calculate(kind, {"rubricas": [
                {"descricao": "Verba A", "valor_centavos": 10000, "quantidade": "2", "multiplicador": "1.5", "ajustes": [{"percentual": "10"}]},
                {"descricao": "Verba B", "valor_centavos": 3000},
            ]})
            self.assertEqual(result["valor_centavos"], 36000)
            self.assertEqual(len(result["linhas"]), 2)

    def test_labor_competencies_produce_separate_auditable_rows(self):
        result = calculate("VERBAS_TRABALHISTAS", {"rubricas": [{
            "descricao": "Horas extras", "competencias": [
                {"competencia": "2026-01", "valor_centavos": 10000},
                {"competencia": "2026-02", "valor_centavos": 12000, "ajustes": [{"percentual": "10"}]},
            ],
        }]})
        self.assertEqual(result["valor_centavos"], 23200)
        self.assertEqual([line["competencia"] for line in result["linhas"]], ["2026-01", "2026-02"])

    def test_fee_result_records_contractual_or_success_type(self):
        result = calculate("HONORARIOS", {"tipo_honorario": "exito", "base_centavos": 100000, "percentual": "15"})
        self.assertEqual(result["tipo_honorario"], "exito")
        self.assertEqual(result["valor_centavos"], 15000)

    def test_rejects_missing_competence_rate_table(self):
        with self.assertRaises(CalculationInputError):
            calculate("ATUALIZACAO_JUROS", {"principal_centavos": 100, "data_inicio": "2026-01-01", "data_referencia": "2026-01-31", "competencias": []})

    def test_rejects_negative_interest_rate(self):
        with self.assertRaises(CalculationInputError):
            calculate("ATUALIZACAO_JUROS", {"principal_centavos": 100, "data_inicio": "2026-01-01", "data_referencia": "2026-01-31", "competencias": [{"competencia": "2026-01", "juros_percentual": "-1"}]})

    def test_rejects_missing_monthly_competence(self):
        with self.assertRaises(CalculationInputError):
            calculate("ATUALIZACAO_JUROS", {"principal_centavos": 100, "data_inicio": "2026-01-01", "data_referencia": "2026-02-28", "competencias": [{"competencia": "2026-01", "indice_percentual": "0", "juros_percentual": "0"}]})

    def test_rejects_malformed_enum_values_without_type_error(self):
        with self.assertRaises(CalculationInputError):
            calculate("PRAZOS_PROCESSUAIS", {"data_inicio": "2026-01-01", "dias": 1, "contagem": []})
        with self.assertRaises(CalculationInputError):
            calculate("HONORARIOS", {"base_centavos": 100, "tipo_honorario": [], "percentual": "0"})


if __name__ == "__main__":
    unittest.main()
