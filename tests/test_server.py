from __future__ import annotations

import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.request import Request, urlopen
from http.server import ThreadingHTTPServer
from unittest.mock import patch

from gromix.server import Handler


class GromixServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.server.daemon_threads = True
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def test_health_endpoint_returns_json(self) -> None:
        with urlopen(self.base + "/api/health", timeout=3) as response:
            data = json.loads(response.read().decode("utf-8"))
            self.assertEqual(response.status, 200)
            self.assertTrue(data["ok"])
            self.assertEqual(data["service"], "Gromix")
            self.assertEqual(data["version"], "0.5.3")

    def test_status_endpoint_returns_local_core(self) -> None:
        with urlopen(self.base + "/api/status", timeout=5) as response:
            data = json.loads(response.read().decode("utf-8"))
            self.assertTrue(data["ready"])
            self.assertEqual(data["generation"], "gromix-native")

    def test_index_uses_versioned_assets_and_disables_cache(self) -> None:
        with urlopen(self.base + "/", timeout=3) as response:
            page = response.read().decode("utf-8")
            self.assertIn("/app.js?v=0.5.3", page)
            self.assertIn("/styles.css?v=0.5.3", page)
            self.assertNotIn("knowledgeFiles", page)
            self.assertNotIn("uploadKnowledge", page)
            self.assertNotIn("LOAD_WORDS.bat", page)
            self.assertIn("Отдельная загрузка не требуется", page)
            self.assertIn("no-store", response.headers.get("Cache-Control", ""))

    def test_upload_file_becomes_searchable_knowledge(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder)
            with patch("gromix.server.KNOWLEDGE_DIR", target), patch("gromix.core.KNOWLEDGE_DIR", target):
                payload = {
                    "filename": "custom-topic.jsonl",
                    "content": json.dumps({
                        "question": "Что такое тестовая система Gromix?",
                        "answer": "Тестовая система Gromix хранит пользовательские знания локально.",
                        "source": "test upload",
                    }, ensure_ascii=False),
                }
                request = Request(
                    self.base + "/api/knowledge/upload",
                    data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urlopen(request, timeout=5) as response:
                    result = json.loads(response.read().decode("utf-8"))
                self.assertTrue(result["ok"])
                self.assertEqual(result["filename"], "custom-topic.jsonl")
                self.assertTrue((target / "user_uploads" / "custom-topic.jsonl").is_file())

                chat_payload = {"message": "Что такое тестовая система Gromix?"}
                chat_request = Request(
                    self.base + "/api/chat",
                    data=json.dumps(chat_payload, ensure_ascii=False).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urlopen(chat_request, timeout=5) as response:
                    answer = json.loads(response.read().decode("utf-8"))["answer"]
                self.assertIn("хранит пользовательские знания локально", answer)

    def test_upload_rejects_unsupported_extension(self) -> None:
        payload = {"filename": "payload.exe", "content": "not allowed"}
        request = Request(
            self.base + "/api/knowledge/upload",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(Exception):
            urlopen(request, timeout=3)

    def test_bundled_dictionaries_install_automatically_and_preserve_user_files(self) -> None:
        from gromix.builtin_data import sync_builtin_dictionaries
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            custom = root / "custom-notes.txt"
            custom.write_text("Мой личный документ должен остаться нетронутым.", encoding="utf-8")
            first = sync_builtin_dictionaries(root)
            managed = root / "dictionaries" / "gromix_builtin"
            self.assertEqual(len(first["installed"]), 2)
            self.assertGreater(len((managed / "russian_words.txt").read_text(encoding="utf-8").split()), 250)
            self.assertGreater(len((managed / "english_words.txt").read_text(encoding="utf-8").split()), 300)
            second = sync_builtin_dictionaries(root)
            self.assertEqual(second["installed"], [])
            self.assertEqual(len(second["unchanged"]), 2)
            self.assertEqual(custom.read_text(encoding="utf-8"), "Мой личный документ должен остаться нетронутым.")

    def test_favicon_is_a_clean_no_content_response(self) -> None:
        with urlopen(self.base + "/favicon.ico", timeout=3) as response:
            self.assertEqual(response.status, 204)


if __name__ == "__main__":
    unittest.main()
