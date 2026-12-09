from __future__ import annotations

from typing import Any

from .core import answer as core_answer
from .core import connect_local_model, core_status


class LocalModelError(RuntimeError):
    """Raised when the local Gromix Core cannot load its knowledge base."""


def local_status(settings: dict | None = None) -> dict[str, Any]:
    return core_status()


def answer(message: str, settings: dict) -> str:
    ok, problem = connect_local_model(settings)
    if not ok:
        raise LocalModelError(problem)
    return core_answer(message, settings)
