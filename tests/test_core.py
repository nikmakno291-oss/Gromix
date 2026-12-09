from __future__ import annotations

import unittest

from gromix.core import _safe_calculation, answer, core_status


class GromixCoreTests(unittest.TestCase):
    def test_builtin_knowledge_base_contains_many_topics(self) -> None:
        status = core_status()
        self.assertGreaterEqual(status["knowledge_items"], 150)

    def test_arithmetic_calculator(self) -> None:
        self.assertEqual(_safe_calculation("Сколько будет 19 * 23?"), "Ответ: 437")

    def test_retrieves_artificial_intelligence_explanation(self) -> None:
        result = answer("Что такое искусственный интеллект?", {})
        self.assertIn("Искусственный интеллект", result)

    def test_retrieves_python_explanation(self) -> None:
        result = answer("Объясни пожалуйста язык Python и для чего его используют", {})
        self.assertIn("Python", result)

    def test_unknown_question_does_not_invent_answer(self) -> None:
        result = answer("Где лежит мой зелёный карандаш под кроватью?", {})
        self.assertIn("достаточных собственных знаний", result)


if __name__ == "__main__":
    unittest.main()
