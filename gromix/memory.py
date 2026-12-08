from __future__ import annotations

import json
from pathlib import Path
from datetime import datetime, timezone

MEMORY_FILE = Path(__file__).resolve().parent.parent / "data" / "memory.json"


def read_memory() -> list[dict]:
    MEMORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not MEMORY_FILE.exists():
        return []
    try:
        data = json.loads(MEMORY_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def add_exchange(user_text: str, assistant_text: str, limit: int = 30) -> None:
    items = read_memory()
    items.append({
        "time": datetime.now(timezone.utc).isoformat(),
        "user": user_text[:4000],
        "assistant": assistant_text[:4000],
    })
    MEMORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    MEMORY_FILE.write_text(json.dumps(items[-limit:], ensure_ascii=False, indent=2), encoding="utf-8")


def clear_memory() -> None:
    MEMORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    MEMORY_FILE.write_text("[]", encoding="utf-8")
