import json
import os
import unittest
from types import SimpleNamespace

os.environ.setdefault("KEALEX_DATABASE_URL", "mysql+pymysql://unit:unit@127.0.0.1/unit")
os.environ.setdefault("KEALEX_SECRET_KEY", "unit-test-only")

from fastapi import HTTPException

from app.api.routes import document_analysis_routes as routes
from app.api.schemas.analysis_schema import MessageIn

ACTOR = {"role": "advogado", "tenant_id": "tenant-a", "sub": "lawyer-a"}


def _document(chunks):
    return SimpleNamespace(
        chunks_json=json.dumps([{"text": text, "page": index + 1} for index, text in enumerate(chunks)]),
        nome="Contrato.pdf", paginas=None,
    )


class ContextOmissionTests(unittest.TestCase):
    def test_context_reports_omission_when_text_exceeds_budget(self):
        document = _document(["clausula de multa " * 200, "clausula de prazo " * 200])
        context, omitted = routes._select_context_info([document], "multa", max_chars=1_000)
        self.assertTrue(omitted)
        self.assertLessEqual(len(context), 1_000 + 200)

    def test_context_reports_no_omission_when_everything_fits(self):
        document = _document(["texto curto sobre o prazo", "outro trecho curto"])
        context, omitted = routes._select_context_info([document], "prazo", max_chars=10_000)
        self.assertFalse(omitted)
        self.assertIn("texto curto", context)

    def test_select_context_keeps_string_contract(self):
        document = _document(["texto curto"])
        self.assertIsInstance(routes._select_context([document], "texto"), str)


class AnswerCutByLimitTests(unittest.TestCase):
    def test_claude_max_tokens_is_detected(self):
        self.assertTrue(routes._answer_cut_by_limit("claude", {"stop_reason": "max_tokens"}))
        self.assertFalse(routes._answer_cut_by_limit("claude", {"stop_reason": "end_turn"}))

    def test_google_max_tokens_is_detected(self):
        self.assertTrue(routes._answer_cut_by_limit("google", {"candidates": [{"finishReason": "MAX_TOKENS"}]}))
        self.assertFalse(routes._answer_cut_by_limit("google", {"candidates": [{"finishReason": "STOP"}]}))

    def test_openai_compatible_length_is_detected(self):
        self.assertTrue(routes._answer_cut_by_limit("openai", {"choices": [{"finish_reason": "length"}]}))
        self.assertFalse(routes._answer_cut_by_limit("openai", {"choices": [{"finish_reason": "stop"}]}))

    def test_missing_finish_reason_is_not_treated_as_cut(self):
        self.assertFalse(routes._answer_cut_by_limit("openai", {"choices": [{}]}))
        self.assertFalse(routes._answer_cut_by_limit("google", {}))


class QuestionLengthTests(unittest.TestCase):
    def test_question_over_limit_is_rejected_with_portuguese_message(self):
        body = MessageIn(content="a" * (routes.MAX_QUESTION_CHARS + 1))
        with self.assertRaises(HTTPException) as ctx:
            routes.send_message("conversa-1", body, request=None, db=None, payload=ACTOR)
        self.assertEqual(ctx.exception.status_code, 413)
        self.assertIn(str(routes.MAX_QUESTION_CHARS), ctx.exception.detail)
        self.assertIsInstance(ctx.exception.detail, str)

    def test_blank_question_is_rejected_before_any_work(self):
        body = MessageIn(content="   ")
        with self.assertRaises(HTTPException) as ctx:
            routes.send_message("conversa-1", body, request=None, db=None, payload=ACTOR)
        self.assertEqual(ctx.exception.status_code, 422)

    def test_schema_accepts_long_text_so_route_can_answer_with_message(self):
        self.assertEqual(len(MessageIn(content="a" * 20_000).content), 20_000)


if __name__ == "__main__":
    unittest.main()
