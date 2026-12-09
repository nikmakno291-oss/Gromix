from __future__ import annotations

from typing import Any

from .core import answer as core_answer
from .core import connect_local_model, core_status
from .language import model_status, train_model


class LocalModelError(RuntimeError):
    """Raised when the local Gromix engine cannot initialize."""


def local_status(settings: dict | None = None) -> dict[str, Any]:
    status = core_status()
    settings = settings or {}
    status.update({
        "generation": "gromix-native",
        "generation_enabled": bool(settings.get("generation_enabled", True)),
        "native_model": model_status(),
        "model_kind": "Gromix native statistical language model",
    })
    return status


def train_native_model() -> dict[str, Any]:
    from .core import _load_records
    texts = []
    for item in _load_records():
        question = str(item.get("question", "")).strip()
        answer = str(item.get("answer", "")).strip()
        if question:
            texts.append(question)
        if answer:
            texts.append(answer)
    return train_model(texts)


def answer(message: str, settings: dict) -> str:
    ok, problem = connect_local_model(settings)
    if not ok:
        raise LocalModelError(problem)
    # The reliable knowledge engine remains active while the native language
    # model is experimental and being trained.
    return core_answer(message, settings)
