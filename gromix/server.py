from __future__ import annotations

import json
import ipaddress
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .engine import LocalModelError, answer, available_models, connect_local_model, local_status
from .memory import add_exchange, clear_memory, read_memory
from .settings import load_settings, save_settings

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
ALLOWED = {"answer_detail", "memory_enabled", "generation_enabled", "model_url", "model_name"}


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
        if path == "/api/health":
            self._json({"ok": True, "service": "Gromix", "version": "0.2.0"})
            return
        if path == "/favicon.ico":
            self.send_response(204)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return
        if path == "/api/settings":
            self._json(load_settings())
            return
        if path == "/api/models":
            self._json(available_models(load_settings()))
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
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        self.send_header("Pragma", "no-cache")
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
                if key == "memory_enabled":
                    if not isinstance(value, bool):
                        continue
                elif key == "answer_detail" and value not in {"short", "normal", "detailed"}:
                    continue
                elif key in {"model_url", "model_name"} and not isinstance(value, str):
                    continue
                elif key == "model_url" and len(value) > 300:
                    continue
                elif key == "model_name" and len(value) > 120:
                    continue
                elif key == "generation_enabled" and not isinstance(value, bool):
                    continue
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


def get_lan_ip() -> str | None:
    # Ask Windows which interface it would use for an outbound IPv4 route.
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("192.0.2.1", 80))
        address = probe.getsockname()[0]
        ip = ipaddress.ip_address(address)
        if ip.is_private and not ip.is_loopback and not ip.is_link_local:
            return address
    except OSError:
        pass
    finally:
        probe.close()

    # Fallback for machines without a default route.
    try:
        for item in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            address = item[4][0]
            ip = ipaddress.ip_address(address)
            if ip.is_private and not ip.is_loopback and not ip.is_link_local:
                return address
    except OSError:
        pass
    return None


def main():
    lan_ip = get_lan_ip()
    print("Gromix Core 0.2.0 запущен.")
    print("На этом ПК: http://127.0.0.1:8766")
    if lan_ip:
        print(f"По Wi-Fi на других устройствах: http://{lan_ip}:8766")
    else:
        print("Не удалось определить IPv4. Проверь подключение Wi-Fi командой ipconfig.")
    print("Сервер принимает подключения на всех сетевых интерфейсах (0.0.0.0:8766).")
    print("Если другие устройства не открывают страницу, разреши входящие подключения TCP 8766 только для частной сети Windows.")
    httpd = ThreadingHTTPServer(("0.0.0.0", 8766), Handler)
    httpd.daemon_threads = True
    httpd.serve_forever()


if __name__ == "__main__":
    main()
