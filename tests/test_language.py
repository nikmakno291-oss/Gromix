from __future__ import annotations
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from gromix.language import tokenize, train_model, model_status, generate

class NativeLanguageModelTests(unittest.TestCase):
 def test_tokenizer_handles_russian_and_punctuation(self):
  self.assertEqual(tokenize("Привет, Gromix!"), ["привет", ",", "gromix", "!"])
 def test_trainer_writes_native_model_and_status(self):
  with tempfile.TemporaryDirectory() as folder:
   target=Path(folder)/"model.json"
   with patch("gromix.language.MODEL_FILE", target):
    result=train_model(["Gromix создаёт собственную модель.", "Собственная модель учится локально."])
    self.assertTrue(result["trained"]); self.assertGreater(result["token_count"],0)
    status=model_status(); self.assertTrue(status["trained"]); self.assertGreater(status["states"],0)
 def test_generator_returns_string(self):
  with tempfile.TemporaryDirectory() as folder:
   target=Path(folder)/"model.json"
   with patch("gromix.language.MODEL_FILE", target):
    train_model(["gromix native engine learns locally."])
    self.assertIsInstance(generate("gromix native"),str)

if __name__ == "__main__": unittest.main()
