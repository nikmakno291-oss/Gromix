from __future__ import annotations

import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parent.parent
MODEL_FILE = ROOT / "data" / "gromix_language_model.json"
TOKEN_RE = re.compile(r"[A-Za-zА-Яа-яЁё0-9]+|[.!?,:;]")


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(text.lower())


def train_model(texts: Iterable[str]) -> dict:
    """Train Gromix's own word-level trigram language model from supplied text."""
    transitions: dict[str, Counter[str]] = defaultdict(Counter)
    token_count = 0
    for text in texts:
        tokens = ["<s>", "<s>", *tokenize(str(text)), "</s>"]
        token_count += max(0, len(tokens) - 2)
        for a, b, target in zip(tokens, tokens[1:], tokens[2:]):
            transitions[a + "\u241f" + b][target] += 1
    serial = {key: dict(counter) for key, counter in transitions.items()}
    MODEL_FILE.parent.mkdir(parents=True, exist_ok=True)
    payload = {"format": "gromix-trigram-v1", "token_count": token_count, "transitions": serial}
    temporary = MODEL_FILE.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    temporary.replace(MODEL_FILE)
    return {"trained": True, "token_count": token_count, "states": len(serial)}


def model_status() -> dict:
    try:
        payload = json.loads(MODEL_FILE.read_text(encoding="utf-8"))
        if payload.get("format") != "gromix-trigram-v1":
            raise ValueError("unknown model format")
        return {
            "trained": True,
            "token_count": int(payload.get("token_count", 0)),
            "states": len(payload.get("transitions", {})),
            "model": "Gromix Trigram LM v1",
        }
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return {"trained": False, "token_count": 0, "states": 0, "model": "Gromix Trigram LM v1"}


def generate(seed: str, max_tokens: int = 48, temperature: float = 0.8) -> str:
    """Generate a short continuation using only Gromix-trained local parameters."""
    try:
        payload = json.loads(MODEL_FILE.read_text(encoding="utf-8"))
        transitions = payload["transitions"]
    except (OSError, KeyError, TypeError, json.JSONDecodeError):
        return ""
    tokens = tokenize(seed)
    a, b = (tokens[-2:] if len(tokens) >= 2 else ["<s>", *(tokens or ["<s>"])][-2:])
    output: list[str] = []
    rng = random.Random()
    for _ in range(max(1, min(max_tokens, 120))):
        choices = transitions.get(a + "\u241f" + b)
        if not choices:
            break
        words = list(choices)
        weights = [max(1, int(choices[word])) for word in words]
        if temperature <= 0.05:
            nxt = max(words, key=lambda word: choices[word])
        else:
            nxt = rng.choices(words, weights=weights, k=1)[0]
        if nxt == "</s>":
            break
        output.append(nxt)
        a, b = b, nxt
        if nxt in {".", "!", "?"} and len(output) >= 12:
            break
    return " ".join(output).strip()
