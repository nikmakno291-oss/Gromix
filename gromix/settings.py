from __future__ import annotations

import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
SETTINGS_FILE = DATA_DIR / "settings.json"
DEFAULTS = {
    "assistant_name": "Gromix",
    "mode": "universal",
    "tone": "friendly",
    "language": "auto",
    "creativity": 55,
    "detail": 60,
    "independence": 65,
    "humor_level": 25,
    "answer_length": "normal",
    "humor": True,
    "memory_enabled": True,
    "model_path": "models/gromix-own-model.gguf",
    "cpu_threads": 2,
    "context_size": 2048,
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
    # Do not reuse the legacy default path: it may contain the previously bundled third-party model.\n    if result.get("model_path") == "models/gromix-model.gguf":\n        result["model_path"] = DEFAULTS["model_path"]\n    return result\n\n\ndef save_settings(settings: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    safe = DEFAULTS.copy()
    safe.update({key: value for key, value in settings.items() if key in DEFAULTS})
    SETTINGS_FILE.write_text(json.dumps(safe, ensure_ascii=False, indent=2), encoding="utf-8")
