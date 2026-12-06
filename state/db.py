"""Единый путь к базе и перенос старого файла из data/."""

import logging
import os
import shutil
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "state" / "bot_state.db"
LEGACY_PATH = ROOT / "data" / "bot_state.db"


def _migrate() -> None:
    """Аккуратно переносит базу из data/ в state/ один раз при старте."""
    if not LEGACY_PATH.exists():
        return

    if DB_PATH.exists():
        logging.warning(
            "Найдены обе базы (%s и %s), использую новую.",
            LEGACY_PATH,
            DB_PATH,
        )
        return

    tmp_path = DB_PATH.with_name(DB_PATH.name + ".tmp")
    try:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)

        # переносим закоммиченные данные из WAL обратно в основной файл
        try:
            legacy = sqlite3.connect(str(LEGACY_PATH))
            legacy.execute("PRAGMA wal_checkpoint(TRUNCATE);")
            legacy.close()
        except sqlite3.Error:
            logging.warning("Не удалось сделать checkpoint старой базы.")

        shutil.copy2(str(LEGACY_PATH), str(tmp_path))
        os.replace(str(tmp_path), str(DB_PATH))

        for suffix in ("-wal", "-shm"):
            legacy_file = LEGACY_PATH.with_name(LEGACY_PATH.name + suffix)
            if legacy_file.exists():
                legacy_file.unlink(missing_ok=True)

        logging.info("База перенесена в %s", DB_PATH)
    except Exception:
        logging.exception("Не удалось перенести базу в state/")
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)


_migrate()
