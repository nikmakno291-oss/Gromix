from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .engine import LocalModelError, answer, connect_local_model, local_status
from .memory import add_exchange, clear_memory, read_memory
from .settings import load_settings, save_settings

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
RANGES = {
    "creativity": (0, 100), "detail": (0, 100),
    "independence": (0, 100), "humor_level": (0, 100),
    "cpu_threads": (1, 32), "context_size": (512, 8192),
}
ALLOWED = {
    "mode", "tone", "language", "creativity", "detail", "independence",
    "humor_level", "humor", "answer_length", "memory_enabled",
    "model_path", "cpu_threads", "context_size",
}
LANGUAGES = {"auto", "ru", "en", "de", "fr", "es", "it", "pt", "tr", "uk", "pl", "zh", "ja", "ko", "ar", "hi"}


class Handler(BaseHTTPRequestHandler):
    def _json(self, data, status=200):
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _body(self):
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size < 0 or size > 20000:
                return {}
            value = json.loads(self.rfile.read(size).decode("utf-8")) if size else {}
            return value if isinstance(value, dict) else {}
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
            return {}

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/settings":
            self._json(load_settings())
            return
        if path == "/api/status":
            self._json(local_status(load_settings()))
            return
        if path == "/api/history":
            settings = load_settings()
            self._json({"items": read_memory()[-30:] if settings.get("memory_enabled", True) else []})
            return
        files = {"/": "index.html", "/index.html": "index.html", "/app.js": "app.js", "/styles.css": "styles.css"}
        if path not in files:
            self.send_error(404)
            return
        target = WEB / files[path]
        try:
            content = target.read_bytes()
        except OSError:
            self.send_error(404)
            return
        kind = "text/html" if target.suffix == ".html" else "text/css" if target.suffix == ".css" else "application/javascript"
        self.send_response(200)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_POST(self):
        path = urlparse(self.path).path
        data = self._body()
        if path == "/api/connect":
            settings = load_settings()
            ok, problem = connect_local_model(settings)
            if not ok:
                self._json({"ok": False, "error": problem}, 503)
                return
            self._json({"ok": True, "status": local_status(settings)})
            return
        if path == "/api/chat":
            message = str(data.get("message", "")).strip()[:4000]
            if not message:
                self._json({"error": "Напиши сообщение."}, 400)
                return
            settings = load_settings()
            try:
                result = answer(message, settings)
            except LocalModelError as exc:
                self._json({"error": str(exc)}, 503)
                return
            if settings.get("memory_enabled", True):
                add_exchange(message, result)
            self._json({"answer": result})
            return
        if path == "/api/settings":
            current = load_settings()
            for key in ALLOWED:
                if key not in data:
                    continue
                value = data[key]
                if key in RANGES:
                    try:
                        low, high = RANGES[key]
                        value = max(low, min(high, int(value)))
                    except (TypeError, ValueError):
                        continue
                elif key in {"humor", "memory_enabled"}:
                    if not isinstance(value, bool):
                        continue
                elif key == "language" and value not in LANGUAGES:
                    continue
                elif key == "mode" and value not in {"chat", "work", "universal"}:
                    continue
                elif key == "tone" and value not in {"friendly", "neutral", "serious", "playful", "professional", "calm"}:
                    continue
                elif key == "answer_length" and value not in {"short", "normal", "detailed"}:
                    continue
                elif key == "model_path":
                    if not isinstance(value, str) or not value.strip():
                        continue
                    value = value.strip()[:1000]
                current[key] = value
            save_settings(current)
            self._json(current)
            return
        if path == "/api/clear-memory":
            clear_memory()
            self._json({"ok": True})
            return
        self._json({"error": "Неизвестный маршрут."}, 404)

    def log_message(self, format, *args):
        print(f"[Gromix] {args[0] if args else format}")


def main():
    print("Gromix запущен: http://127.0.0.1:8765")
    print("Локальная модель будет загружена при первом сообщении.")
    ThreadingHTTPServer(("127.0.0.1", 8765), Handler).serve_forever()


if __name__ == "__main__":
    main()
