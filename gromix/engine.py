from __future__ import annotations

import json
import os
import subprocess
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from .memory import read_memory

ROOT = Path(__file__).resolve().parent.parent
RUNTIME = ROOT / "runtime"
DATA = ROOT / "data"
LOCAL_HOST = "127.0.0.1"
LOCAL_PORT = 8766
LOCAL_URL = f"http://{LOCAL_HOST}:{LOCAL_PORT}"
LANGUAGES = {
    "auto": "языке пользователя", "ru": "русском", "en": "английском",
    "de": "немецком", "fr": "французском", "es": "испанском",
    "it": "итальянском", "pt": "португальском", "tr": "турецком",
    "uk": "украинском", "pl": "польском", "zh": "китайском",
    "ja": "японском", "ko": "корейском", "ar": "арабском", "hi": "хинди",
}

_MODEL_PROCESS: subprocess.Popen | None = None
_MODEL_PATH: str | None = None
_MODEL_LOCK = threading.Lock()


class LocalModelError(RuntimeError):
    """Raised when the local model cannot be started or reached."""


def _resolve_model_path(settings: dict) -> Path:
    raw = str(settings.get("model_path", "models/gromix-own-model.gguf")).strip()
    path = Path(raw).expanduser()
    return path if path.is_absolute() else (ROOT / path).resolve()


def _find_runtime() -> Path | None:
    candidates = [
        RUNTIME / "llama-server.exe",
        RUNTIME / "llama-server",
        RUNTIME / "build" / "bin" / "llama-server.exe",
        RUNTIME / "build" / "bin" / "llama-server",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    for name in ("llama-server.exe", "llama-server"):
        found = next(RUNTIME.rglob(name), None) if RUNTIME.exists() else None
        if found:
            return found
    return None


def local_status(settings: dict) -> dict:
    model = _resolve_model_path(settings)
    runtime = _find_runtime()
    running = _MODEL_PROCESS is not None and _MODEL_PROCESS.poll() is None
    return {
        "mode": "local",
        "model_exists": model.is_file(),
        "model_path": str(model),
        "runtime_installed": runtime is not None,
        "runtime_path": str(runtime) if runtime else "",
        "model_running": running,
        "ready": model.is_file() and runtime is not None,
    }


def _server_healthy() -> bool:
    try:
        with urllib.request.urlopen(LOCAL_URL + "/health", timeout=1.5) as response:
            return response.status == 200
    except Exception:
        return False


def _ensure_local_model(settings: dict) -> tuple[bool, str]:
    global _MODEL_PROCESS, _MODEL_PATH
    model = _resolve_model_path(settings)
    if not model.is_file():
        return False, (
            "Файл модели GGUF не найден. Открой GROMIX_APP.pyw, выбери свой локальный файл .gguf "
            "и нажми «Сохранить и запустить». Сам установщик движка не создаёт и не обучает веса модели."
        )
    runtime = _find_runtime()
    if runtime is None:
        return False, (
            "Локальный движок ещё не установлен. Открой GROMIX_APP.pyw и нажми «Сохранить и запустить» — "
            "приложение установит движок автоматически."
        )
    model_key = str(model)
    with _MODEL_LOCK:
        if _MODEL_PROCESS is not None and _MODEL_PROCESS.poll() is not None:
            _MODEL_PROCESS = None
            _MODEL_PATH = None
        if _MODEL_PROCESS is not None and _MODEL_PATH != model_key:
            _MODEL_PROCESS.terminate()
            try:
                _MODEL_PROCESS.wait(timeout=8)
            except subprocess.TimeoutExpired:
                _MODEL_PROCESS.kill()
            _MODEL_PROCESS = None
            _MODEL_PATH = None
        if _server_healthy() and _MODEL_PATH == model_key:
            return True, ""
        if _MODEL_PROCESS is None:
            DATA.mkdir(parents=True, exist_ok=True)
            log = open(DATA / "local_model.log", "a", encoding="utf-8")
            threads = max(1, min(32, int(settings.get("cpu_threads", 2))))
            context = max(512, min(8192, int(settings.get("context_size", 2048))))
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
            try:
                _MODEL_PROCESS = subprocess.Popen(
                    [
                        str(runtime), "--model", str(model),
                        "--host", LOCAL_HOST, "--port", str(LOCAL_PORT),
                        "--ctx-size", str(context), "--threads", str(threads),
                        "--threads-batch", str(threads), "--n-gpu-layers", "0",
                        "--parallel", "1",
                    ],
                    cwd=ROOT, stdin=subprocess.DEVNULL,
                    stdout=log, stderr=subprocess.STDOUT,
                    creationflags=flags,
                )
                _MODEL_PATH = model_key
            except OSError as exc:
                log.close()
                return False, f"Не удалось запустить локальный движок: {exc}"
        for _ in range(180):
            if _MODEL_PROCESS is None or _MODEL_PROCESS.poll() is not None:
                return False, (
                    "Локальный движок завершился при загрузке модели. "
                    "Проверь data/local_model.log и свободную оперативную память."
                )
            if _server_healthy():
                return True, ""
            time.sleep(1)
    return False, "Модель загружается слишком долго. Проверь data/local_model.log."


def connect_local_model(settings: dict) -> tuple[bool, str]:
    """Start the local GGUF server and wait until its health endpoint responds."""
    return _ensure_local_model(settings)


def answer(message: str, settings: dict) -> str:
    ready, problem = _ensure_local_model(settings)
    if not ready:
        raise LocalModelError(problem)

    history = read_memory()[-8:] if settings.get("memory_enabled", True) else []
    language = LANGUAGES.get(settings.get("language", "auto"), "языке пользователя")
    system = (
        f"Ты Gromix — локальный ИИ-помощник. Отвечай на {language}; при авто-режиме "
        f"определи язык сообщения. Стиль: {settings.get('tone', 'friendly')}. "
        f"Режим: {settings.get('mode', 'universal')}. "
        f"Креативность: {settings.get('creativity', 55)}/100. "
        f"Подробность: {settings.get('detail', 60)}/100. "
        f"Самостоятельность: {settings.get('independence', 65)}/100. "
        f"Юмор: {'разрешён' if settings.get('humor', True) else 'отключён'}. "
        f"Длина ответа: {settings.get('answer_length', 'normal')}. "
        "Будь честным, не выдумывай факты и соблюдай безопасные ограничения."
    )
    messages = [{"role": "system", "content": system}]
    for item in history:
        if item.get("user"):
            messages.append({"role": "user", "content": str(item["user"])})
        if item.get("assistant"):
            messages.append({"role": "assistant", "content": str(item["assistant"])})
    messages.append({"role": "user", "content": message})
    payload = json.dumps({
        "model": "gromix-local",
        "messages": messages,
        "temperature": max(0.0, min(1.5, float(settings.get("creativity", 55)) / 100)),
        "max_tokens": 768,
    }, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        LOCAL_URL + "/v1/chat/completions",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=240) as response:
            data = json.loads(response.read().decode("utf-8"))
        return str(data["choices"][0]["message"]["content"]).strip() or "Модель вернула пустой ответ."
    except urllib.error.HTTPError as exc:
        detail = exc.read(1000).decode("utf-8", errors="replace")
        return f"Ошибка локальной модели ({exc.code}): {detail or exc.reason}"
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError, IndexError, TypeError, OSError) as exc:
        return f"Не удалось получить ответ от локальной модели: {exc}. Проверь data/local_model.log."
