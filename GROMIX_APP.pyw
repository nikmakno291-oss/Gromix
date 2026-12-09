from __future__ import annotations

import json
import os
import shutil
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
KNOWLEDGE = ROOT / "knowledge"
PROFILES_FILE = DATA / "app_profiles.json"
URL = "http://127.0.0.1:8766"
EXPECTED_SERVER_VERSION = "0.2.0"
SUPPORTED_DOCS = {".txt", ".md", ".rst", ".csv", ".json", ".jsonl"}


def read_profiles() -> dict:
    DATA.mkdir(parents=True, exist_ok=True)
    try:
        saved = json.loads(PROFILES_FILE.read_text(encoding="utf-8"))
        profiles = saved.get("profiles", {}) if isinstance(saved, dict) else {}
        if isinstance(profiles, dict) and profiles:
            active = saved.get("active_profile", next(iter(profiles)))
            if active not in profiles:
                active = next(iter(profiles))
            cleaned = {}
            for name, config in profiles.items():
                cleaned[str(name)] = {
                    **DEFAULTS,
                    **{k: v for k, v in config.items() if k in DEFAULTS}
                } if isinstance(config, dict) else DEFAULTS.copy()
            return {"active_profile": active, "profiles": cleaned}
    except (OSError, json.JSONDecodeError, AttributeError):
        pass
    initial = load_settings()
    return {"active_profile": "Основной профиль", "profiles": {"Основной профиль": initial}}


def write_profiles(data: dict) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    temp = PROFILES_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(PROFILES_FILE)


def request_json(path: str, payload: dict | None = None, timeout: float = 5.0) -> dict:
    body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        URL + path,
        data=body,
        headers={"Content-Type": "application/json"},
        method="GET" if payload is None else "POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            data = {}
        raise RuntimeError(data.get("error") or f"Локальный сервер ответил с кодом {exc.code}.") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Не удалось подключиться к локальному серверу: {exc.reason}") from exc
    try:
        result = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError("Сервер вернул не JSON. Закрой старый процесс Gromix и повтори запуск.") from exc
    if not isinstance(result, dict):
        raise RuntimeError("Локальный сервер вернул некорректный ответ.")
    return result


def count_local_documents() -> int:
    KNOWLEDGE.mkdir(parents=True, exist_ok=True)
    return sum(1 for p in KNOWLEDGE.rglob("*") if p.is_file() and p.suffix.lower() in SUPPORTED_DOCS)


def count_builtin_knowledge() -> int:
    source = ROOT / "gromix" / "core_knowledge.jsonl"
    try:
        return sum(1 for line in source.read_text(encoding="utf-8").splitlines() if line.strip())
    except OSError:
        return 0


class GromixSetup:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Gromix — настройка приложения")
        self.root.geometry("650x690")
        self.root.minsize(590, 620)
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
        tk.Label(title, text="CORE 0.1  ·  ЛОКАЛЬНАЯ СИСТЕМА ЗНАНИЙ",
                 fg="#7892bb", bg="#0b1020",
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(2, 0))

        wrap = tk.Frame(self.root, bg="#0b1020")
        wrap.pack(fill="both", expand=True, padx=20, pady=8)
        canvas = tk.Canvas(wrap, bg="#0b1020", highlightthickness=0)
        scroll = ttk.Scrollbar(wrap, orient="vertical", command=canvas.yview)
        self.form = tk.Frame(canvas, bg="#0b1020")
        self.form.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=self.form, anchor="nw", width=570)
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        canvas.bind_all("<MouseWheel>", lambda e: canvas.yview_scroll(int(-e.delta / 120), "units"))

        self._section("ПРОФИЛЬ")
        box = tk.Frame(self.form, bg="#0b1020")
        box.pack(fill="x", padx=8, pady=5)
        tk.Label(box, text="Сохранённые настройки", fg="#b8c8e5", bg="#0b1020",
                 font=("Segoe UI", 10)).pack(anchor="w")
        self.profile_choice = ttk.Combobox(box, state="readonly", values=list(self.profiles["profiles"]))
        self.profile_choice.pack(fill="x", pady=(5, 8))
        self.profile_choice.bind("<<ComboboxSelected>>", lambda _e: self.load_profile(self.profile_choice.get()))
        self._entry("profile_name", "Название профиля", "Основной профиль")

        self._section("БАЗА ЗНАНИЙ")
        tk.Label(self.form,
                 text="Добавляй собственные TXT, Markdown и другие текстовые материалы — поиск будет выполняться прямо на компьютере.",
                 fg="#a9bbd8", bg="#0b1020", wraplength=550, justify="left",
                 font=("Segoe UI", 9)).pack(anchor="w", padx=9, pady=(2, 8))
        actions = tk.Frame(self.form, bg="#0b1020")
        actions.pack(fill="x", padx=8, pady=3)
        tk.Button(actions, text="＋ Добавить документы", command=self.add_documents,
                  bg="#22385c", fg="white", activebackground="#304d79",
                  relief="flat", padx=13, pady=10).pack(side="left")
        tk.Button(actions, text="Открыть папку знаний", command=self.open_knowledge_folder,
                  bg="#172640", fg="#dce7fb", activebackground="#263b5d",
                  relief="flat", padx=13, pady=10).pack(side="left", padx=8)
        self.knowledge_label = tk.Label(self.form, text="", fg="#8fb7ff", bg="#0b1020",
                                        font=("Segoe UI", 9))
        self.knowledge_label.pack(anchor="w", padx=9, pady=(3, 8))

        self._section("ОТВЕТЫ")
        self._choice("answer_detail", "Подробность ответа", [
            ("Кратко", "short"), ("Обычно", "normal"), ("Подробно", "detailed")
        ])
        self._check("memory_enabled", "Сохранять историю диалогов на этом компьютере", True)

        tk.Label(self.form,
                 text="Gromix Core 0.1 не использует чужие языковые модели. Сейчас он ищет ответы во встроенной базе и твоих документах. Свободная генерация собственной обученной нейросетью — следующий этап разработки.",
                 fg="#7387a8", bg="#0b1020", wraplength=550, justify="left",
                 font=("Segoe UI", 9)).pack(anchor="w", padx=9, pady=(14, 18))

        self.status = tk.StringVar(value="Настрой профиль и нажми «Сохранить и запустить».")
        tk.Label(self.root, textvariable=self.status, fg="#a9c0e8", bg="#0b1020",
                 font=("Segoe UI", 9), wraplength=590, justify="left").pack(fill="x", padx=28, pady=(0, 8))

        buttons = tk.Frame(self.root, bg="#0b1020")
        buttons.pack(fill="x", padx=25, pady=(0, 18))
        tk.Button(buttons, text="Удалить профиль", command=self.delete_profile,
                  bg="#222d43", fg="#dce7fb", activebackground="#344562",
                  relief="flat", padx=12, pady=11).pack(side="left")
        tk.Button(buttons, text="Сохранить профиль", command=self.save_profile,
                  bg="#22385c", fg="white", activebackground="#304d79",
                  relief="flat", padx=15, pady=11).pack(side="left", padx=8)
        self.launch_button = tk.Button(
            buttons, text="Сохранить и запустить", command=self.save_and_launch,
            bg="#3479ff", fg="white", activebackground="#4b8aff",
            relief="flat", padx=18, pady=11, font=("Segoe UI", 10, "bold")
        )
        self.launch_button.pack(side="right")
        self.refresh_knowledge_label()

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

    def _check(self, key: str, label: str, default: bool) -> None:
        self.vars[key] = tk.BooleanVar(value=default)
        tk.Checkbutton(self.form, text=label, variable=self.vars[key], bg="#0b1020",
                       fg="#c5d4ed", activebackground="#0b1020", activeforeground="white",
                       selectcolor="#172844", font=("Segoe UI", 10)).pack(anchor="w", padx=8, pady=5)

    def _collect(self) -> dict:
        result = load_settings()
        for key in DEFAULTS:
            if key in self.vars:
                value = self.vars[key].get()
                if key in self.choice_maps:
                    value = self.choice_maps[key].get(str(value), value)
                result[key] = value
        result["assistant_name"] = "Gromix"
        return result

    def load_profile(self, name: str) -> None:
        config = {**DEFAULTS, **self.profiles["profiles"].get(name, {})}
        self.vars["profile_name"].set(name)
        for key in DEFAULTS:
            if key in self.vars:
                value = config.get(key, DEFAULTS[key])
                if key in self.choice_maps:
                    value = next((title for title, stored in self.choice_maps[key].items() if stored == value), str(value))
                self.vars[key].set(value)
        self.profile_choice.set(name)
        self.refresh_knowledge_label()

    def _profile_name(self) -> str:
        name = self.vars["profile_name"].get().strip()
        if not name or len(name) > 48:
            raise ValueError("Название профиля должно содержать от 1 до 48 символов.")
        return name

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
            self.refresh_knowledge_label()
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

    def add_documents(self) -> None:
        selected = filedialog.askopenfilenames(
            title="Добавить локальные материалы в базу Gromix",
            filetypes=[
                ("Текстовые материалы", "*.txt *.md *.rst *.csv *.json *.jsonl"),
                ("Все файлы", "*.*"),
            ],
        )
        if not selected:
            return
        KNOWLEDGE.mkdir(parents=True, exist_ok=True)
        added = 0
        for raw in selected:
            source = Path(raw)
            if source.suffix.lower() not in SUPPORTED_DOCS:
                continue
            if not source.is_file() or source.stat().st_size > 5_000_000:
                continue
            destination = KNOWLEDGE / source.name
            index = 2
            while destination.exists():
                destination = KNOWLEDGE / f"{source.stem}_{index}{source.suffix}"
                index += 1
            try:
                shutil.copy2(source, destination)
                added += 1
            except OSError:
                continue
        self.refresh_knowledge_label()
        self.status.set(f"Добавлено документов: {added}. Они останутся на этом компьютере.")

    def open_knowledge_folder(self) -> None:
        KNOWLEDGE.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            os.startfile(str(KNOWLEDGE))
        else:
            webbrowser.open(KNOWLEDGE.as_uri())

    def refresh_knowledge_label(self) -> None:
        self.knowledge_label.configure(
            text=f"Встроенная база: {count_builtin_knowledge()} тем · Твои документы: {count_local_documents()}"
        )

    def save_and_launch(self) -> None:
        if self.busy or not self.save_profile(quiet=True):
            return
        self.busy = True
        self.launch_button.configure(state="disabled", text="Запускаю Gromix…")
        self.status.set("Запускаю локальный Core и проверяю базу знаний…")
        threading.Thread(target=self._launch_worker, daemon=True).start()

    def _launch_worker(self) -> None:
        try:
            try:
                health = request_json("/api/health", timeout=2)
                if health.get("service") != "Gromix" or health.get("version") != EXPECTED_SERVER_VERSION:
                    raise RuntimeError("На новом порту отвечает неизвестная версия сервера Gromix.")
            except Exception:
                DATA.mkdir(parents=True, exist_ok=True)
                log = (DATA / "gromix.log").open("a", encoding="utf-8")
                flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
                subprocess.Popen(
                    [sys.executable, "-m", "gromix.server"],
                    cwd=ROOT, stdin=subprocess.DEVNULL,
                    stdout=log, stderr=subprocess.STDOUT,
                    creationflags=flags,
                )
                log.close()
                for _ in range(40):
                    try:
                        health = request_json("/api/health", timeout=2)
                        if health.get("service") == "Gromix" and health.get("version") == EXPECTED_SERVER_VERSION:
                            break
                        raise RuntimeError("Запустилась неподходящая версия сервера Gromix.")
                    except Exception:
                        time.sleep(0.5)
                else:
                    raise RuntimeError(f"Локальный сервер не запустился или не прошёл проверку версии. Проверь {DATA / 'gromix.log'}.")
            self.root.after(0, lambda: self.status.set("Проверяю локальную базу Gromix…"))
            result = request_json("/api/connect", {}, timeout=20)
            if not result.get("ok"):
                raise RuntimeError(result.get("error", "Не удалось подготовить локальную базу."))
            self.root.after(0, self._launch_success)
        except Exception as exc:
            message = str(exc)
            self.root.after(0, lambda m=message: self._launch_failed(m))

    def _launch_success(self) -> None:
        self.busy = False
        self.launch_button.configure(state="normal", text="Сохранить и запустить")
        self.status.set("Gromix Core готов. Открываю чат…")
        webbrowser.open(URL)

    def _launch_failed(self, error: str) -> None:
        self.busy = False
        self.launch_button.configure(state="normal", text="Сохранить и запустить")
        self.status.set("Не удалось запустить Gromix. Профиль сохранён.")
        messagebox.showerror("Gromix", error)


if __name__ == "__main__":
    window = tk.Tk()
    GromixSetup(window)
    window.mainloop()
