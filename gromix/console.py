from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
LOG_FILE = DATA / "gromix.log"
URL = "http://127.0.0.1:8766"
EXPECTED_VERSION = "0.5.3"


def request_health(timeout: float = 1.5) -> dict | None:
    request = urllib.request.Request(URL + "/api/health", headers={"User-Agent": "Gromix-Console"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
        if isinstance(data, dict) and data.get("service") == "Gromix":
            return data
    except (OSError, ValueError, urllib.error.URLError):
        pass
    return None


def get_lan_ip() -> str | None:
    import socket
    import ipaddress

    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("192.0.2.1", 80))
        address = probe.getsockname()[0]
        parsed = ipaddress.ip_address(address)
        if parsed.is_private and not parsed.is_loopback and not parsed.is_link_local:
            return address
    except OSError:
        pass
    finally:
        probe.close()
    return None


class GromixConsole:
    def __init__(self) -> None:
        self.process: subprocess.Popen | None = None
        self.log_handle = None

    def start(self) -> None:
        current = request_health()
        if current:
            version = current.get("version", "неизвестна")
            if version != EXPECTED_VERSION:
                print(f"Уже работает старая версия Gromix ({version}). Закрой старый процесс и обнови проект.")
                return
            print(f"Gromix уже запущен (версия {version}).")
            self.show_addresses()
            return
        DATA.mkdir(parents=True, exist_ok=True)
        self.log_handle = LOG_FILE.open("a", encoding="utf-8")
        options = {
            "cwd": str(ROOT),
            "stdin": subprocess.DEVNULL,
            "stdout": self.log_handle,
            "stderr": subprocess.STDOUT,
        }
        if os.name == "nt":
            options["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        try:
            self.process = subprocess.Popen([sys.executable, "-m", "gromix.server"], **options)
        except OSError:
            self.log_handle.close()
            self.log_handle = None
            raise
        print("Запускаю Gromix...")
        for _ in range(30):
            if self.process.poll() is not None:
                self.process = None
                self._close_log()
                raise RuntimeError(f"Сервер завершился. Проверь журнал: {LOG_FILE}")
            health = request_health(timeout=1)
            if health:
                if health.get("version") != EXPECTED_VERSION:
                    self.stop()
                    raise RuntimeError(f"Обнаружена другая версия сервера: {health.get('version')}. Обнови Gromix.")
                print("Gromix успешно запущен.")
                self.show_addresses()
                return
            time.sleep(0.5)
        self.stop()
        raise RuntimeError(f"Сервер не ответил за 15 секунд. Проверь журнал: {LOG_FILE}")

    def stop(self) -> None:
        if self.process is None or self.process.poll() is not None:
            if request_health():
                print("Сервер отвечает, но запущен не этой консолью. Закрой его из того окна, где он был запущен.")
            else:
                print("Gromix уже остановлен.")
            self._close_log()
            return
        print("Останавливаю Gromix...")
        self.process.terminate()
        try:
            self.process.wait(timeout=8)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(timeout=3)
        self.process = None
        self._close_log()
        print("Gromix остановлен.")

    def status(self) -> None:
        health = request_health()
        if not health:
            print("Статус: Gromix остановлен или не отвечает.")
            return
        print(f"Статус: работает | версия {health.get('version', 'неизвестна')}")
        self.show_addresses()

    def show_addresses(self) -> None:
        print(f"На этом компьютере: {URL}")
        address = get_lan_ip()
        if address:
            print(f"В той же Wi-Fi сети: http://{address}:8766")

    def open_chat(self) -> None:
        if not request_health():
            print("Сначала запусти Gromix.")
            return
        webbrowser.open(URL)
        print("Открываю веб-чат в браузере.")

    def update(self) -> None:
        if (self.process is not None and self.process.poll() is None) or request_health():
            print("Перед обновлением останови Gromix (пункт 2).")
            return
        script = ROOT / "UPDATE_GROMIX.ps1"
        if not script.is_file():
            print("Не найден UPDATE_GROMIX.ps1.")
            return
        print("Запускаю обновление из GitHub...")
        result = subprocess.run(
            ["powershell.exe", "-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)],
            cwd=ROOT,
        )
        if result.returncode == 0:
            print("Обновление завершено. Перезапусти Gromix (пункт 1).")
        else:
            print(f"Обновление завершилось с кодом {result.returncode}.")

    def _close_log(self) -> None:
        if self.log_handle is not None:
            self.log_handle.close()
            self.log_handle = None

    def run(self) -> None:
        print("========================================")
        print("          GROMIX CONSOLE 0.5.3")
        print("========================================")
        print("Управление локальным сервером Gromix.")
        while True:
            print("\n1. Запустить Gromix")
            print("2. Остановить Gromix")
            print("3. Перезапустить Gromix")
            print("4. Статус и адреса")
            print("5. Открыть веб-чат")
            print("6. Обновить Gromix")
            print("7. Открыть папку базы знаний")
            print("8. Открыть журнал работы")
            print("0. Выход")
            choice = input("\nGromix > ").strip()
            try:
                if choice == "1":
                    self.start()
                elif choice == "2":
                    self.stop()
                elif choice == "3":
                    self.stop()
                    self.start()
                elif choice == "4":
                    self.status()
                elif choice == "5":
                    self.open_chat()
                elif choice == "6":
                    self.update()
                elif choice == "7":
                    folder = ROOT / "knowledge"
                    folder.mkdir(parents=True, exist_ok=True)
                    os.startfile(str(folder)) if os.name == "nt" else webbrowser.open(folder.as_uri())
                elif choice == "8":
                    if LOG_FILE.is_file():
                        os.startfile(str(LOG_FILE)) if os.name == "nt" else webbrowser.open(LOG_FILE.as_uri())
                    else:
                        print("Журнал пока не создан. Сначала запусти Gromix.")
                elif choice == "0":
                    self.stop()
                    print("Консоль Gromix закрыта.")
                    return
                else:
                    print("Неизвестная команда. Выбери пункт от 0 до 8.")
            except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
                print(f"Ошибка: {exc}")


def main() -> None:
    manager = GromixConsole()
    try:
        manager.run()
    except (KeyboardInterrupt, EOFError):
        print("\nЗакрываю консоль Gromix...")
        manager.stop()


if __name__ == "__main__":
    main()
