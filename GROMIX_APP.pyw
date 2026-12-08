from __future__ import annotations

import json
import shutil
import urllib.request
import subprocess
import sys
import threading
import time
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import messagebox

ROOT = Path(__file__).resolve().parent
HOST = "127.0.0.1"
PORT = 8765
URL = f"http://{HOST}:{PORT}"
LOG_DIR = ROOT / "data"
LOG_FILE = LOG_DIR / "gromix.log"


def is_running() -> bool:
    try:
        with urllib.request.urlopen(URL + "/api/settings", timeout=1.5) as response:
            data = json.loads(response.read().decode("utf-8"))
            return response.status == 200 and isinstance(data, dict) and "assistant_name" in data
    except Exception:
        return False


class GromixLauncher:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.process: subprocess.Popen | None = None
        self.root.title("Gromix")
        self.root.geometry("420x250")
        self.root.minsize(380, 230)
        self.root.configure(bg="#0b1020")

        tk.Label(root, text="Gromix", fg="#e8efff", bg="#0b1020",
                 font=("Segoe UI", 25, "bold")).pack(pady=(24, 4))
        tk.Label(root, text="AI workspace", fg="#91a4c7", bg="#0b1020",
                 font=("Segoe UI", 10)).pack()

        self.status = tk.StringVar(value="Готов к запуску")
        tk.Label(root, textvariable=self.status, fg="#c6d5f3", bg="#0b1020",
                 font=("Segoe UI", 10)).pack(pady=18)

        row = tk.Frame(root, bg="#0b1020")
        row.pack()
        tk.Button(row, text="Запустить Gromix", command=self.start,
                  bg="#2864dc", fg="white", activebackground="#3978ef",
                  relief="flat", padx=16, pady=9).pack(side="left", padx=5)
        tk.Button(row, text="Открыть Gromix", command=self.open_app,
                  bg="#1c2943", fg="#e8efff", activebackground="#293b5e",
                  relief="flat", padx=16, pady=9).pack(side="left", padx=5)

        tk.Label(root, text=URL, fg="#8296bd", bg="#0b1020",
                 font=("Segoe UI", 9)).pack(pady=15)
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def start(self) -> None:
        if is_running():
            self.status.set("Gromix уже запущен")
            self.open_app()
            return
        if self.process and self.process.poll() is None:
            self.status.set("Gromix запускается...")
            return
        self.status.set("Запускаю сервер...")
        threading.Thread(target=self._start_worker, daemon=True).start()

    def _start_worker(self) -> None:
        try:
            LOG_DIR.mkdir(parents=True, exist_ok=True)
            log = open(LOG_FILE, "a", encoding="utf-8")
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
            process = subprocess.Popen(
                [sys.executable, "-m", "gromix.server"],
                cwd=ROOT, stdin=subprocess.DEVNULL,
                stdout=log, stderr=subprocess.STDOUT,
                creationflags=flags
            )
            self.process = process
            for _ in range(40):
                if is_running():
                    self.root.after(0, self._ready)
                    return
                if process.poll() is not None:
                    break
                time.sleep(0.5)
            self.root.after(0, self._failed)
        except Exception as exc:
            self.root.after(0, lambda: self._error(str(exc)))

    def _ready(self) -> None:
        self.status.set("Gromix запущен")
        self.open_app()

    def _failed(self) -> None:
        self.status.set("Не удалось запустить Gromix")
        messagebox.showerror(
            "Ошибка запуска",
            f"Сервер не запустился. Проверь файл журнала:\n{LOG_FILE}"
        )

    def _error(self, error: str) -> None:
        self.status.set("Ошибка запуска")
        messagebox.showerror("Gromix", error)

    def open_app(self) -> None:
        if not is_running():
            self.status.set("Сначала нажми «Запустить Gromix»")
            return
        for browser in ("msedge", "chrome"):
            executable = shutil.which(browser)
            if executable:
                try:
                    subprocess.Popen(
                        [executable, f"--app={URL}"],
                        cwd=ROOT,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
                    )
                    return
                except OSError:
                    pass
        webbrowser.open(URL)

    def close(self) -> None:
        # Closing the launcher must not stop the server behind the app window.
        self.root.destroy()


if __name__ == "__main__":
    window = tk.Tk()
    GromixLauncher(window)
    window.mainloop()
