from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .engine import answer
from .memory import add_exchange, clear_memory, read_memory
from .settings import load_settings, save_settings

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"


class Handler(BaseHTTPRequestHandler):
    def _json(self, data: dict, status: int = 200) -> None:
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _body(self) -> dict:
        size = min(int(self.headers.get("Content-Length", "0")), 20000)
        if size <= 0:
            return {}
        try:
            value = json.loads(self.rfile.read(size).decode("utf-8"))
            return value if isinstance(value, dict) else {}
        except (UnicodeDecodeError, json.JSONDecodeError):
            return {}

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/api/settings":
            self._json(load_settings())
            return
        if path == "/api/history":
            self._json({"items": read_memory()[-30:]})
            return
        if path in ("/", "/index.html"):
            target = WEB / "index.html"
        elif path == "/app.js":
            target = WEB / "app.js"
        elif path == "/styles.css":
            target = WEB / "styles.css"
        else:
            self.send_error(404)
            return
        content = target.read_bytes()
        content_type = "text/html; charset=utf-8" if target.suffix == ".html" else "text/css; charset=utf-8" if target.suffix == ".css" else "application/javascript; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        data = self._body()
        if path == "/api/chat":
            message = str(data.get("message", "")).strip()[:4000]
            if not message:
                self._json({"error": "Напиши сообщение."}, 400)
                return
            settings = load_settings()
            result = answer(message, settings)
            if settings.get("memory_enabled", True):
                add_exchange(message, result)
            self._json({"answer": result})
            return
        if path == "/api/settings":
            current = load_settings()
            allowed = {"mode", "tone", "humor", "answer_length", "memory_enabled", "ollama_enabled", "ollama_url", "ollama_model"}
            current.update({k: v for k, v in data.items() if k in allowed})
            current["mode"] = current["mode"] if current["mode"] in ("chat", "work", "universal") else "universal"
            current["tone"] = current["tone"] if current["tone"] in ("friendly", "neutral", "serious", "playful") else "friendly"
            current["answer_length"] = current["answer_length"] if current["answer_length"] in ("short", "normal", "detailed") else "normal"
            current["humor"] = bool(current["humor"])
            current["memory_enabled"] = bool(current["memory_enabled"])
            current["ollama_enabled"] = bool(current["ollama_enabled"])
            save_settings(current)
            self._json(current)
            return
        if path == "/api/clear-memory":
            clear_memory()
            self._json({"ok": True})
            return
        self._json({"error": "Неизвестный маршрут."}, 404)

    def log_message(self, format: str, *args) -> None:
        print(f"[Gromix] {args[0] if args else format}")


def main() -> None:
    host, port = "127.0.0.1", 8765
    print("Gromix запущен: http://127.0.0.1:8765")
    print("Остановка: Ctrl+C")
    ThreadingHTTPServer((host, port), Handler).serve_forever()


if __name__ == "__main__":
    main()
