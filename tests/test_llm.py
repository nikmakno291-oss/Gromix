from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from gromix.llm import generate, list_models


class FakeResponse:
    def __init__(self, payload: dict):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self.payload


class LocalGenerationTests(unittest.TestCase):
    def test_lists_installed_models(self):
        with patch("gromix.llm.urlopen", return_value=FakeResponse({"models": [{"name": "tiny-model"}]})):
            models, error = list_models({"model_url": "http://127.0.0.1:11434"})
        self.assertEqual(models, ["tiny-model"])
        self.assertIsNone(error)

    def test_generates_answer_with_selected_local_model(self):
        responses = [
            FakeResponse({"models": [{"name": "tiny-model"}]}),
            FakeResponse({"message": {"content": "Сгенерированный ответ"}}),
        ]
        with patch("gromix.llm.urlopen", side_effect=responses) as mocked:
            answer, error = generate(
                "Объясни тему",
                {"model_url": "http://127.0.0.1:11434", "model_name": "tiny-model"},
                context="Краткий справочный фрагмент",
                history=[],
            )
        self.assertEqual(answer, "Сгенерированный ответ")
        self.assertIsNone(error)
        self.assertEqual(mocked.call_count, 2)

    def test_invalid_model_url_returns_clear_error(self):
        models, error = list_models({"model_url": "file:///tmp/model"})
        self.assertEqual(models, [])
        self.assertIsNotNone(error)


if __name__ == "__main__":
    unittest.main()
