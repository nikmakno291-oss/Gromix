from __future__ import annotations

import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen


def _base_url(settings: dict) -> str:
    value = str(settings.get("model_url", "http://127.0.0.1:11434")).strip().rstrip("/")
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("Укажи корректный адрес локального сервера модели, например http://127.0.0.1:11434")
    return value


def list_models(settings: dict | None = None) -> tuple[list[str], str | None]:
    settings = settings or {}
    try:
        url = _base_url(settings) + "/api/tags"
        request = Request(url, headers={"Accept": "application/json"})
        with urlopen(request, timeout=3) as response:
            payload = json.loads(response.read().decode("utf-8"))
        models = [str(item.get("name", "")).strip() for item in payload.get("models", []) if item.get("name")]
        return models, None
    except (OSError, ValueError, json.JSONDecodeError, HTTPError, URLError) as exc:
        return [], str(exc)


def generate(message: str, settings: dict, context: str = "", history: list[dict] | None = None) -> tuple[str | None, str | None]:
    try:
        base = _base_url(settings)
        models, problem = list_models(settings)
        if problem:
            return None, "Локальный сервер ИИ не найден. Запусти Ollama и проверь, что модель установлена."
        selected = str(settings.get("model_name", "")).strip()
        model = selected if selected in models else (models[0] if models else "")
        if not model:
            return None, "В Ollama пока нет установленных моделей. Сначала добавь текстовую модель."
        system = (
            "Ты Gromix — универсальный разговорный ИИ-помощник. Отвечай на языке пользователя, "
            "понятно, содержательно и по существу. Не утверждай, что знаешь то, чего не знаешь. "
            "Используй предоставленные материалы как справочный контекст, но не ограничивайся ими. "
            "Если контекст не содержит ответа, рассуждай на основе общих знаний модели и обозначай неопределённость."
        )
        if context:
            system += "\n\nДополнительные материалы из локальной базы знаний Gromix (могут быть неполными):\n" + context
        messages = [{"role": "system", "content": system}]
        for item in (history or [])[-8:]:
            user_text = str(item.get("user", "")).strip()
            assistant_text = str(item.get("assistant", "")).strip()
            if user_text and assistant_text:
                messages.append({"role": "user", "content": user_text[:3000]})
                messages.append({"role": "assistant", "content": assistant_text[:5000]})
        messages.append({"role": "user", "content": message})
        body = json.dumps({
            "model": model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": 0.7},
        }).encode("utf-8")
        request = Request(
            base + "/api/chat", data=body,
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=180) as response:
            payload = json.loads(response.read().decode("utf-8"))
        result = str(payload.get("message", {}).get("content", "")).strip()
        if not result:
            return None, "Модель вернула пустой ответ. Попробуй ещё раз."
        return result, None
    except (OSError, ValueError, json.JSONDecodeError, HTTPError, URLError) as exc:
        return None, f"Не удалось получить ответ от локальной модели: {exc}"
