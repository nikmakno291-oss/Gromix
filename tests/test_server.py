from __future__ import annotations

import json
import threading
import unittest
from urllib.request import urlopen
from http.server import ThreadingHTTPServer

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

    def test_status_endpoint_returns_local_core(self) -> None:
        with urlopen(self.base + "/api/status", timeout=5) as response:
            data = json.loads(response.read().decode("utf-8"))
            self.assertTrue(data["ready"])
            self.assertEqual(data["generation"], "gromix-native")

    def test_index_uses_versioned_assets_and_disables_cache(self) -> None:
        with urlopen(self.base + "/", timeout=3) as response:
            page = response.read().decode("utf-8")
            self.assertIn("/app.js?v=0.4.0", page)
            self.assertIn("/styles.css?v=0.4.0", page)
            self.assertIn("settingsPanel", page)
            self.assertIn("no-store", response.headers.get("Cache-Control", ""))

    def test_favicon_is_a_clean_no_content_response(self) -> None:
        with urlopen(self.base + "/favicon.ico", timeout=3) as response:
            self.assertEqual(response.status, 204)


if __name__ == "__main__":
    unittest.main()
