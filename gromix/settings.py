from __future__ import annotations

import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
SETTINGS_FILE = DATA_DIR / "settings.json"
DEFAULTS = {
    "assistant_name": "Gromix",
    "answer_detail": "normal",
    "memory_enabled": True,
    "generation_enabled": True,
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
        for key, value in stored.items():
            if key in DEFAULTS:
                result[key] = value
    if result.get("answer_detail") not in {"short", "normal", "detailed"}:
        result["answer_detail"] = DEFAULTS["answer_detail"]
    for key in ("memory_enabled", "generation_enabled"):
        if not isinstance(result.get(key), bool):
            result[key] = DEFAULTS[key]
    return result


def save_settings(settings: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    safe = DEFAULTS.copy()
    safe.update({key: value for key, value in settings.items() if key in DEFAULTS})
    SETTINGS_FILE.write_text(json.dumps(safe, ensure_ascii=False, indent=2), encoding="utf-8")
