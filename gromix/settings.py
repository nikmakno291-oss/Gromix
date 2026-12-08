from __future__ import annotations

import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
SETTINGS_FILE = DATA_DIR / "settings.json"
DEFAULTS = {
    "assistant_name": "Gromix",
    "mode": "universal",
    "tone": "friendly",
    "humor": True,
    "answer_length": "normal",
    "memory_enabled": True,
    "ollama_enabled": False,
    "ollama_url": "http://localhost:11434",
    "ollama_model": "qwen2.5:0.5b",
}


def load_settings() -> dict:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not SETTINGS_FILE.exists():
        save_settings(DEFAULTS)
        return DEFAULTS.copy()
    try:
        stored = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        stored = {}
    result = DEFAULTS.copy()
    if isinstance(stored, dict):
        result.update({key: value for key, value in stored.items() if key in DEFAULTS})
    return result


def save_settings(settings: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    safe = DEFAULTS.copy()
    safe.update({key: value for key, value in settings.items() if key in DEFAULTS})
    SETTINGS_FILE.write_text(json.dumps(safe, ensure_ascii=False, indent=2), encoding="utf-8")
