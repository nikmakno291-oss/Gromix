from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from gromix.settings import DEFAULTS, load_settings, save_settings

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
PROFILES_FILE = DATA / "app_profiles.json"
URL = "http://127.0.0.1:8765"


def read_profiles() -> dict:
    DATA.mkdir(parents=True, exist_ok=True)
    try:
        saved = json.loads(PROFILES_FILE.read_text(encoding="utf-8"))
        profiles = saved.get("profiles", {}) if isinstance(saved, dict) else {}
        if isinstance(profiles, dict) and profiles:
            active = saved.get("active_profile", next(iter(profiles)))
            if active not in profiles:
                active = next(iter(profiles))
            return {"active_profile": active, "profiles": profiles}
    except (OSError, json.JSONDecodeError, AttributeError):
        pass
    initial = load_settings()
    return {"active_profile": "Основной профиль", "profiles": {"Основной профиль": initial}}


def write_profiles(data: dict) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    temp = PROFILES_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(PROFILES_FILE)


def model_file(settings: dict) -> Path:
    raw = str(settings.get("model_path", DEFAULTS["model_path"])).strip()
    path = Path(raw).expanduser()
    path = path if path.is_absolute() else (ROOT / path).resolve()
    if path.is_file():
        return path
    models_dir = ROOT / "models"
    if models_dir.is_dir():
        candidates = sorted(models_dir.rglob("*.gguf"), key=lambda item: item.stat().st_size, reverse=True)
        if candidates:
            return candidates[0]
    return path


def request_json(path: str, payload: dict | None = None, timeout: float = 3.0) -> dict:
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        URL + path,
        data=data,
        headers={"Content-Type": "application/json"},
        method="GET" if payload is None else "POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            body = json.loads(raw)
        except json.JSONDecodeError:
            body = {}
        raise RuntimeError(body.get("error") or f"Локальный сервер вернул ошибку {exc.code}.") from exc
    try:
        result = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError("Сервер Gromix вернул не JSON. Проверь, что запущена новая версия приложения.") from exc
    if not isinstance(result, dict):
        raise RuntimeError("Некорректный ответ локального сервера.")
    return result


def runtime_installed() -> bool:
    runtime = ROOT / "runtime"
    names = {"llama-server.exe", "llama-server"}
    if not runtime.exists():
        return False
    return any(p.name in names for p in runtime.rglob("*") if p.is_file())


class GromixSetup:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Gromix — настройка приложения")
        self.root.geometry("690x790")
        self.root.minsize(620, 680)
        self.root.configure(bg="#0b1020")
        self.profiles = read_profiles()
        self.vars: dict[str, tk.Variable] = {}
        self.choice_maps: dict[str, dict[str, object]] = {}
        self.busy = False
        self._build()
        self.load_profile(self.profiles["active_profile"])

    def _build(self) -> None:
        title = tk.Frame(self.root, bg="#0b1020")
        title.pack(fill="x", padx=26, pady=(20, 8))
        tk.Label(title, text="Gromix", fg="#eaf1ff", bg="#0b1020",
                 font=("Segoe UI", 25, "bold")).pack(anchor="w")
        tk.Label(title, text="НАСТРОЙКА ПРИЛОЖЕНИЯ", fg="#7892bb", bg="#0b1020",
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(2, 0))

        canvas_wrap = tk.Frame(self.root, bg="#0b1020")
        canvas_wrap.pack(fill="both", expand=True, padx=20, pady=8)
        canvas = tk.Canvas(canvas_wrap, bg="#0b1020", highlightthickness=0)
        scroll = ttk.Scrollbar(canvas_wrap, orient="vertical", command=canvas.yview)
        self.form = tk.Frame(canvas, bg="#0b1020")
        self.form.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=self.form, anchor="nw", width=620)
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        canvas.bind_all("<MouseWheel>", lambda e: canvas.yview_scroll(int(-e.delta / 120), "units"))

        self._section("ПРОФИЛЬ НАСТРОЕК")
        row = tk.Frame(self.form, bg="#0b1020")
        row.pack(fill="x", padx=8, pady=5)
        tk.Label(row, text="Сохранённые профили", fg="#b8c8e5", bg="#0b1020",
                 font=("Segoe UI", 10)).pack(anchor="w")
        self.profile_choice = ttk.Combobox(row, state="readonly", values=list(self.profiles["profiles"]))
        self.profile_choice.pack(fill="x", pady=(5, 8))
        self.profile_choice.bind("<<ComboboxSelected>>", lambda _e: self.load_profile(self.profile_choice.get()))
        self._entry("profile_name", "Название профиля", "Основной профиль")

        self._section("ЛОКАЛЬНАЯ МОДЕЛЬ")
        model_row = tk.Frame(self.form, bg="#0b1020")
        model_row.pack(fill="x", padx=8, pady=5)
        tk.Label(model_row, text="Файл модели GGUF", fg="#b8c8e5", bg="#0b1020",
                 font=("Segoe UI", 10)).pack(anchor="w")
        model_line = tk.Frame(model_row, bg="#0b1020")
        model_line.pack(fill="x", pady=(5, 0))
        self.vars["model_path"] = tk.StringVar()
        tk.Entry(model_line, textvariable=self.vars["model_path"], bg="#14213a", fg="#edf3ff",
                 insertbackground="white", relief="flat").pack(side="left", fill="x", expand=True, ipady=9)
        tk.Button(model_line, text="Обзор…", command=self.browse_model, bg="#22385c", fg="white",
                  relief="flat", padx=13, pady=8).pack(side="left", padx=(7, 0))
        self.runtime_label = tk.Label(self.form, text="", fg="#9db1d1", bg="#0b1020",
                                      font=("Segoe UI", 9), justify="left", wraplength=590)
        self.runtime_label.pack(anchor="w", padx=9, pady=(3, 8))

        self._section("ПОВЕДЕНИЕ GROMIX")
        self._choice("mode", "Режим работы", [("Универсальный", "universal"), ("Общение", "chat"), ("Работа", "work")])
        self._choice("tone", "Характер", [("Дружелюбный", "friendly"), ("Нейтральный", "neutral"),
                      ("Серьёзный", "serious"), ("Игривый", "playful"),
                      ("Профессиональный", "professional"), ("Спокойный", "calm")])
        self._choice("language", "Язык ответов", [("Автоматически", "auto"), ("Русский", "ru"),
                      ("English", "en"), ("Deutsch", "de"), ("Français", "fr"),
                      ("Español", "es"), ("Українська", "uk")])
        self._choice("answer_length", "Длина ответа", [("Короткая", "short"), ("Обычная", "normal"), ("Подробная", "detailed")])
        self._scale("creativity", "Креативность", 55)
        self._scale("detail", "Подробность", 60)
        self._scale("independence", "Самостоятельность", 65)
        self._check("humor", "Разрешить юмор", True)
        self._check("memory_enabled", "Сохранять историю диалогов", True)

        self._section("ПРОИЗВОДИТЕЛЬНОСТЬ")
        self._number("cpu_threads", "Потоки процессора (CPU)", 2, 1, 32)
        self._choice("context_size", "Размер контекста", [(str(x), x) for x in (512, 1024, 2048, 4096, 8192)])

        self.status = tk.StringVar(value="Выбери профиль, настрой параметры и нажми «Сохранить и запустить».")
        tk.Label(self.root, textvariable=self.status, fg="#a9c0e8", bg="#0b1020",
                 font=("Segoe UI", 9), wraplength=620, justify="left").pack(fill="x", padx=28, pady=(0, 8))

        buttons = tk.Frame(self.root, bg="#0b1020")
        buttons.pack(fill="x", padx=25, pady=(0, 18))
        tk.Button(buttons, text="Удалить профиль", command=self.delete_profile,
                  bg="#222d43", fg="#dce7fb", activebackground="#344562",
                  relief="flat", padx=12, pady=11).pack(side="left")
        tk.Button(buttons, text="Сохранить профиль", command=self.save_profile,
                  bg="#22385c", fg="white", activebackground="#304d79",
                  relief="flat", padx=15, pady=11).pack(side="left", padx=8)
        self.launch_button = tk.Button(buttons, text="Сохранить и запустить",
                  command=self.save_and_launch, bg="#3479ff", fg="white",
                  activebackground="#4b8aff", relief="flat", padx=18, pady=11,
                  font=("Segoe UI", 10, "bold"))
        self.launch_button.pack(side="right")
        self.refresh_runtime_label()

    def _section(self, text: str) -> None:
        tk.Label(self.form, text=text, fg="#6f9de9", bg="#0b1020",
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=8, pady=(16, 5))

    def _entry(self, key: str, label: str, default: str) -> None:
        box = tk.Frame(self.form, bg="#0b1020")
        box.pack(fill="x", padx=8, pady=5)
        tk.Label(box, text=label, fg="#b8c8e5", bg="#0b1020",
                 font=("Segoe UI", 10)).pack(anchor="w")
        self.vars[key] = tk.StringVar(value=default)
        tk.Entry(box, textvariable=self.vars[key], bg="#14213a", fg="#edf3ff",
                 insertbackground="white", relief="flat").pack(fill="x", pady=(5, 0), ipady=8)

    def _choice(self, key: str, label: str, choices: list[tuple[str, object]]) -> None:
        box = tk.Frame(self.form, bg="#0b1020")
        box.pack(fill="x", padx=8, pady=5)
        tk.Label(box, text=label, fg="#b8c8e5", bg="#0b1020",
                 font=("Segoe UI", 10)).pack(anchor="w")
        self.vars[key] = tk.StringVar()
        self.choice_maps[key] = {str(title): value for title, value in choices}
        combo = ttk.Combobox(box, textvariable=self.vars[key], state="readonly",
                             values=[title for title, _value in choices])
        combo.pack(fill="x", pady=(5, 0), ipady=3)

    def _scale(self, key: str, label: str, default: int) -> None:
        box = tk.Frame(self.form, bg="#0b1020")
        box.pack(fill="x", padx=8, pady=5)
        top = tk.Frame(box, bg="#0b1020")
        top.pack(fill="x")
        tk.Label(top, text=label, fg="#b8c8e5", bg="#0b1020",
                 font=("Segoe UI", 10)).pack(side="left")
        value = tk.StringVar(value=str(default))
        tk.Label(top, textvariable=value, fg="#8fb7ff", bg="#0b1020",
                 font=("Segoe UI", 9)).pack(side="right")
        self.vars[key] = tk.IntVar(value=default)
        tk.Scale(box, from_=0, to=100, orient="horizontal", variable=self.vars[key],
                 command=lambda v, var=value: var.set(str(int(float(v)))),
                 bg="#0b1020", fg="#b8c8e5", troughcolor="#1b2e4d",
                 highlightthickness=0, activebackground="#4b88ff",
                 showvalue=False, bd=0).pack(fill="x")

    def _check(self, key: str, label: str, default: bool) -> None:
        self.vars[key] = tk.BooleanVar(value=default)
        tk.Checkbutton(self.form, text=label, variable=self.vars[key], bg="#0b1020",
                       fg="#c5d4ed", activebackground="#0b1020", activeforeground="white",
                       selectcolor="#172844", font=("Segoe UI", 10)).pack(anchor="w", padx=8, pady=5)

    def _number(self, key: str, label: str, default: int, low: int, high: int) -> None:
        box = tk.Frame(self.form, bg="#0b1020")
        box.pack(fill="x", padx=8, pady=5)
        tk.Label(box, text=label, fg="#b8c8e5", bg="#0b1020",
                 font=("Segoe UI", 10)).pack(anchor="w")
        self.vars[key] = tk.StringVar(value=str(default))
        spin = tk.Spinbox(box, from_=low, to=high, textvariable=self.vars[key],
                          bg="#14213a", fg="#edf3ff", insertbackground="white",
                          buttonbackground="#22385c", relief="flat", width=8)
        spin.pack(anchor="w", pady=(5, 0), ipady=5)

    def _collect(self) -> dict:
        result = load_settings()
        for key in DEFAULTS:
            if key in self.vars:
                value = self.vars[key].get()
                if key in self.choice_maps:
                    value = self.choice_maps[key].get(str(value), value)
                if key in {"creativity", "detail", "independence", "cpu_threads", "context_size"}:
                    value = int(value)
                result[key] = value
        result["model_path"] = self.vars["model_path"].get().strip()
        result["assistant_name"] = "Gromix"
        return result

    def _profile_name(self) -> str:
        name = self.vars["profile_name"].get().strip()
        if not name:
            raise ValueError("Укажи название профиля.")
        if len(name) > 48:
            raise ValueError("Название профиля должно быть не длиннее 48 символов.")
        return name

    def load_profile(self, name: str) -> None:
        config = self.profiles["profiles"].get(name, DEFAULTS)
        config = {**DEFAULTS, **config}
        self.vars["profile_name"].set(name)
        for key in DEFAULTS:
            if key in self.vars:
                try:
                    value = config.get(key, DEFAULTS[key])
                    if key in self.choice_maps:
                        value = next((title for title, stored in self.choice_maps[key].items() if stored == value), str(value))
                    self.vars[key].set(value)
                except (tk.TclError, TypeError):
                    pass
        self.vars["model_path"].set(str(config.get("model_path", DEFAULTS["model_path"])))
        self.profile_choice.set(name)
        self.refresh_runtime_label()

    def refresh_runtime_label(self) -> None:
        path = model_file(self._collect()) if "model_path" in self.vars else ROOT / DEFAULTS["model_path"]
        if path.is_file():
            self.vars["model_path"].set(str(path))
        runtime_text = "движок установлен" if runtime_installed() else "движок будет установлен автоматически"
        model_text = "модель найдена" if path.is_file() else "файл модели пока не найден"
        self.runtime_label.configure(text=f"Локально: {runtime_text}. GGUF: {model_text}. Интернет нужен только для первой установки движка.")

    def browse_model(self) -> None:
        selected = filedialog.askopenfilename(
            title="Выбери локальную ИИ-модель Gromix",
            filetypes=[("Модели GGUF", "*.gguf"), ("Все файлы", "*.*")]
        )
        if selected:
            self.vars["model_path"].set(selected)
            self.refresh_runtime_label()

    def save_profile(self, quiet: bool = False) -> bool:
        try:
            name = self._profile_name()
            config = self._collect()
            self.profiles["profiles"][name] = config
            self.profiles["active_profile"] = name
            write_profiles(self.profiles)
            save_settings(config)
            self.profile_choice.configure(values=list(self.profiles["profiles"]))
            self.profile_choice.set(name)
            self.status.set(f"Профиль «{name}» сохранён.")
            self.refresh_runtime_label()
            if not quiet:
                messagebox.showinfo("Gromix", f"Профиль «{name}» сохранён.")
            return True
        except (ValueError, OSError) as exc:
            messagebox.showerror("Gromix", str(exc))
            return False

    def delete_profile(self) -> None:
        name = self.profile_choice.get()
        profiles = self.profiles["profiles"]
        if name not in profiles:
            return
        if len(profiles) <= 1:
            messagebox.showwarning("Gromix", "Нельзя удалить последний профиль.")
            return
        if not messagebox.askyesno("Удалить профиль", f"Удалить профиль «{name}»?"):
            return
        del profiles[name]
        next_name = next(iter(profiles))
        self.profiles["active_profile"] = next_name
        write_profiles(self.profiles)
        self.profile_choice.configure(values=list(profiles))
        self.load_profile(next_name)
        self.status.set(f"Профиль «{name}» удалён.")

    def save_and_launch(self) -> None:
        if self.busy:
            return
        if not self.save_profile(quiet=True):
            return
        config = load_settings()
        path = model_file(config)
        if path.is_file() and str(path) != str(Path(config.get("model_path", "")).expanduser().resolve()):
            self.vars["model_path"].set(str(path))
            if not self.save_profile(quiet=True):
                return
            config = load_settings()
        if not path.is_file():
            selected = filedialog.askopenfilename(
                title="Найди скачанную локальную модель Gromix",
                filetypes=[("Модели GGUF", "*.gguf"), ("Все файлы", "*.*")]
            )
            if not selected:
                self.status.set("Профиль сохранён. Для ответов нужна локальная модель GGUF.")
                messagebox.showwarning(
                    "Модель не выбрана",
                    "Настройки сохранены. Выбери файл .gguf своей модели Gromix, чтобы приложение могло отвечать."
                )
                return
            self.vars["model_path"].set(selected)
            if not self.save_profile(quiet=True):
                return
            config = load_settings()
        self.busy = True
        self.launch_button.configure(state="disabled", text="Подготовка Gromix…")
        self.status.set("Проверяю модель и подготавливаю локальное подключение…")
        threading.Thread(target=self._launch_worker, args=(config,), daemon=True).start()

    def _launch_worker(self, config: dict) -> None:
        try:
            if not runtime_installed():
                self.root.after(0, lambda: self.status.set("Устанавливаю локальный движок…"))
                script = ROOT / "INSTALL_LOCAL_AI.ps1"
                if not script.is_file():
                    raise RuntimeError("Не найден INSTALL_LOCAL_AI.ps1. Обнови файлы Gromix.")
                powershell = os.environ.get("SystemRoot", r"C:\Windows") + r"\System32\WindowsPowerShell\v1.0\powershell.exe"
                if not Path(powershell).is_file():
                    powershell = "powershell.exe"
                log_path = DATA / "runtime_install.log"
                DATA.mkdir(parents=True, exist_ok=True)
                with log_path.open("a", encoding="utf-8") as log:
                    result = subprocess.run(
                        [powershell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)],
                        cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, timeout=900
                    )
                if result.returncode != 0 or not runtime_installed():
                    raise RuntimeError(f"Не удалось установить локальный движок. Журнал: {log_path}")
            self.root.after(0, lambda: self.status.set("Запускаю локальный сервер…"))
            try:
                request_json("/api/status", timeout=2)
            except Exception:
                DATA.mkdir(parents=True, exist_ok=True)
                log = (DATA / "gromix.log").open("a", encoding="utf-8")
                flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
                subprocess.Popen(
                    [sys.executable, "-m", "gromix.server"], cwd=ROOT,
                    stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                    creationflags=flags
                )
                log.close()
                for _ in range(60):
                    try:
                        request_json("/api/status", timeout=2)
                        break
                    except Exception:
                        time.sleep(0.5)
                else:
                    raise RuntimeError(f"Локальный сервер не запустился. Проверь {DATA / 'gromix.log'}")
            self.root.after(0, lambda: self.status.set("Подключаю локальную модель…"))
            request_json("/api/connect", {}, timeout=240)
            self.root.after(0, self._launch_success)
        except Exception as exc:
            message = str(exc)
            self.root.after(0, lambda m=message: self._launch_failed(m))

    def _launch_success(self) -> None:
        self.busy = False
        self.launch_button.configure(state="normal", text="Сохранить и запустить")
        self.status.set("Модель подключена. Открываю Gromix…")
        webbrowser.open(URL)

    def _launch_failed(self, error: str) -> None:
        self.busy = False
        self.launch_button.configure(state="normal", text="Сохранить и запустить")
        self.status.set("Gromix не запущен. Профиль при этом сохранён.")
        messagebox.showerror("Не удалось запустить Gromix", error)


if __name__ == "__main__":
    app = tk.Tk()
    GromixSetup(app)
    app.mainloop()
