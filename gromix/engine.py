from __future__ import annotations

import json
import urllib.error
import urllib.request

from .memory import read_memory


def _ollama_answer(message: str, settings: dict) -> str | None:
    if not settings.get("ollama_enabled"):
        return None
    base = str(settings.get("ollama_url", "http://localhost:11434")).rstrip("/")
    model = str(settings.get("ollama_model", "qwen2.5:0.5b"))
    history = read_memory()[-8:] if settings.get("memory_enabled", True) else []
    context = "\n".join(f'Пользователь: {x.get("user", "")}\nGromix: {x.get("assistant", "")}' for x in history)
    tone = settings.get("tone", "friendly")
    mode = settings.get("mode", "universal")
    humor = "Юмор можно использовать уместно." if settings.get("humor") else "Не используй шутки."
    length = settings.get("answer_length", "normal")
    prompt = (
        f"Ты Gromix — самостоятельный локальный ИИ-помощник. Отвечай на языке пользователя. "
        f"Стиль: {tone}. Режим: {mode}. Длина ответа: {length}. {humor}\n"
        "Будь честным: не выдумывай факты и сообщай, если чего-то не знаешь. "
        "Не помогай причинять вред людям или совершать опасные действия.\n"
        f"Недавний контекст:\n{context}\n\nСообщение пользователя: {message}"
    )
    payload = json.dumps({"model": model, "prompt": prompt, "stream": False}).encode("utf-8")
    request = urllib.request.Request(
        f"{base}/api/generate", data=payload,
        headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            data = json.loads(response.read().decode("utf-8"))
        answer = data.get("response", "").strip()
        return answer or "Локальная модель вернула пустой ответ. Попробуй ещё раз."
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        return f"Не удалось связаться с Ollama: {exc}. Проверь, запущена ли Ollama и загружена ли модель."


def answer(message: str, settings: dict) -> str:
    local = _ollama_answer(message, settings)
    if local is not None:
        return local
    text = message.strip()
    lowered = text.casefold()
    if any(word in lowered for word in ("как тебя зовут", "твое имя", "твоё имя", "кто ты")):
        return "Я Gromix — локальный ИИ-помощник. Пока я работаю в базовом режиме; подключи локальную языковую модель в настройках, чтобы получать более содержательные ответы."
    if any(word in lowered for word in ("привет", "здравствуй", "хай", "hello")):
        return "Привет! Я Gromix ⚡ Чем займёмся?"
    if "помощь" in lowered or "что умеешь" in lowered:
        return "Я могу вести простой диалог, сохранять историю на этом компьютере и подключаться к локальной модели через Ollama. Открой «Настройки», чтобы выбрать режим и характер ответов."
    return (
        "Я получил сообщение, но сейчас работаю без языковой модели и не могу качественно "
        "сгенерировать ответ на произвольный вопрос. Открой «Настройки» и включи подключение "
        "к Ollama, если она установлена на этом компьютере."
    )
