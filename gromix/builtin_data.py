from __future__ import annotations

import hashlib
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSET_DIR = Path(__file__).resolve().parent / "assets" / "dictionaries"
MANAGED_DIR_NAME = "gromix_builtin"
BUILTIN_FILES = ("russian_words.txt", "english_words.txt")


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sync_builtin_dictionaries(knowledge_dir: Path | None = None) -> dict:
    """Install bundled dictionaries into the knowledge folder without touching user files.

    Gromix-owned files live in knowledge/dictionaries/gromix_builtin. Files elsewhere
    in knowledge are user data and are never overwritten or removed by this routine.
    """
    base = Path(knowledge_dir) if knowledge_dir is not None else ROOT / "knowledge"
    target_dir = base / "dictionaries" / MANAGED_DIR_NAME
    target_dir.mkdir(parents=True, exist_ok=True)
    installed = []
    unchanged = []
    for name in BUILTIN_FILES:
        source = ASSET_DIR / name
        if not source.is_file():
            raise FileNotFoundError(f"Bundled Gromix dictionary is missing: {source}")
        payload = source.read_bytes()
        destination = target_dir / name
        if destination.is_file() and _digest(destination.read_bytes()) == _digest(payload):
            unchanged.append(name)
            continue
        temporary = destination.with_suffix(destination.suffix + ".tmp")
        try:
            temporary.write_bytes(payload)
            os.replace(temporary, destination)
        finally:
            if temporary.exists():
                temporary.unlink()
        installed.append(name)
    return {
        "directory": str(target_dir),
        "installed": installed,
        "unchanged": unchanged,
        "files": len(BUILTIN_FILES),
        "bytes": sum((target_dir / name).stat().st_size for name in BUILTIN_FILES),
    }
