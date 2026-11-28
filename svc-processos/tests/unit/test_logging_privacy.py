import ast
import unittest
from pathlib import Path


PHASE_ROUTES = Path(__file__).resolve().parents[2] / "app/api/routes/phase_routes.py"


class ProcessLogPrivacyTests(unittest.TestCase):
    def test_phase_transition_logs_do_not_include_phase_labels(self):
        source = PHASE_ROUTES.read_text(encoding="utf-8")
        tree = ast.parse(source)
        logger_calls = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in {"debug", "info", "warning", "error", "exception"}
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "logger"
        ]

        self.assertTrue(logger_calls)
        for call in logger_calls:
            with self.subTest(line=call.lineno):
                rendered = ast.get_source_segment(source, call) or ""
                self.assertNotIn("fase.label", rendered)


if __name__ == "__main__":
    unittest.main()
