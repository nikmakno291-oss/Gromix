from __future__ import annotations

from typing import Any

from .core import answer as core_answer
from .core import connect_local_model, core_status, relevant_context
from .llm import generate, list_models


class LocalModelError(RuntimeError):
    """Raised when the local Gromix knowledge system cannot load."""


def local_status(settings: dict | None = None) -> dict[str, Any]:
    status = core_status()
    settings = settings or {}
    status["generation"] = "ollama"
    status["model_url"] = settings.get("model_url", "http://127.0.0.1:11434")
    status["model_name"] = settings.get("model_name", "")
    status["generation_enabled"] = bool(settings.get("generation_enabled", True))
    return status


def available_models(settings: dict | None = None) -> dict[str, Any]:
    models, problem = list_models(settings or {})
    return {"models": models, "ok": problem is None, "error": problem}


def answer(message: str, settings: dict) -> str:
    ok, problem = connect_local_model(settings)
    if not ok:
        raise LocalModelError(problem)
    if settings.get("generation_enabled", True):
        context = relevant_context(message, limit=4)
        from .memory import read_memory
        history = read_memory() if settings.get("memory_enabled", True) else []
        generated, error = generate(message, settings, context, history)
        if generated:
            return generated
        local = core_answer(message, settings)
        if "пока нет подходящего материала" not in local:
            return local + "\n\n— Ответ сформирован локальным ядром знаний: генеративная модель сейчас недоступна."
        return (
            "Я пока не могу сгенерировать ответ: " + (error or "локальная модель недоступна") +
            "\n\nОткрой «Настройки ИИ», проверь адрес Ollama и наличие установленной модели."
        )
    return core_answer(message, settings)
