"""Единый путь к базе и перенос старого файла из data/."""

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "state" / "bot_state.db"
LEGACY_PATH = ROOT / "data" / "bot_state.db"

_SUFFIXES = ("-wal", "-shm")


def _migrate() -> None:
    """Переносит базу из data/ в state/ при первом запуске новой версии."""
    if not LEGACY_PATH.exists() or DB_PATH.exists():
        return
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(LEGACY_PATH), str(DB_PATH))
    for suffix in _SUFFIXES:
        legacy = LEGACY_PATH.with_name(LEGACY_PATH.name + suffix)
        if legacy.exists():
            shutil.move(str(legacy), str(DB_PATH) + suffix)


_migrate()
