"""Демо-пользователи для проверки рейтинга.

Запуск из корня проекта:
    python scripts/seed_demo.py seed    # добавить демо-пользователей
    python scripts/seed_demo.py clean   # удалить только демо-пользователей
    python scripts/seed_demo.py show    # показать, что сейчас в базе

Скрипт трогает только ID из диапазона 990000000–990000099,
реальные пользователи не затрагиваются.
"""

import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services import reputation  # noqa: E402

DEMO_MIN = 990_000_000
DEMO_MAX = 990_000_099

# (смещение id, username, display_name, публичный?, очки, серия)
DEMO_USERS = [
    (1, "dima_demo", "Дмитрий", True, 140, 5),
    (2, "ramis_demo", "Рамис", True, 95, 2),
    (3, "arthur_demo", "Артур", True, 60, 1),
    (4, "george_demo", "Георгий", True, 30, 1),
    (5, None, "Скрытый пользователь", False, 120, 7),
    (6, "anon_demo", "Аноним", False, 15, 0),
    (7, "liza_demo", "Лиза", True, 210, 12),
    (8, None, "Без ника", True, 45, 3),
    (9, "kirill_demo", "Кирилл", True, 75, 4),
    (10, "nastya_demo", "Настя", False, 55, 2),
    (11, "legend_demo", "Легенда", True, 260, 15),
    (12, "veteran_demo", "Ветеран", True, 25, 20),
    (13, "verylongnickname_123", "Очень Длинное Имя", False, 70, 2),
    (14, "verylongusername_456", "Длинный Ник", True, 50, 1),
]

GENERATED = 14  # столько «фоновых» пользователей, чтобы было 3 страницы


def _clean(conn: sqlite3.Connection) -> int:
    cur = conn.execute(
        "DELETE FROM users WHERE user_id BETWEEN ? AND ?", (DEMO_MIN, DEMO_MAX)
    )
    conn.execute(
        "DELETE FROM actions WHERE user_id BETWEEN ? AND ?", (DEMO_MIN, DEMO_MAX)
    )
    conn.commit()
    return cur.rowcount


def seed() -> None:
    conn = reputation._conn()
    _clean(conn)

    rows = list(DEMO_USERS)
    for index in range(GENERATED):
        offset = len(DEMO_USERS) + index + 1
        rows.append(
            (
                offset,
                f"demo_{offset}",
                f"Демо {offset}",
                index % 3 != 0,
                100 - offset,
                index % 5,
            )
        )

    for offset, username, name, is_public, points, streak in rows:
        conn.execute(
            "INSERT INTO users "
            "(user_id, username, display_name, is_public, consent_decided, points, streak, last_day) "
            "VALUES (?, ?, ?, ?, 1, ?, ?, ?)",
            (
                DEMO_MIN + offset,
                username,
                name,
                int(is_public),
                points,
                streak,
                reputation.today(),
            ),
        )
    conn.commit()

    print(f"добавлено демо-пользователей: {len(rows)}")
    print(f"в рейтинге: {len(rows)}")
    print(f"страниц в топе: {(len(rows) + 9) // 10}")
    print("теперь откройте «Лидеры» в боте")


def clean() -> None:
    conn = reputation._conn()
    removed = _clean(conn)
    print(f"удалено демо-пользователей: {removed}")


def show() -> None:
    conn = reputation._conn()
    rows = conn.execute(
        "SELECT user_id, username, display_name, is_public, points, streak "
        "FROM users ORDER BY points DESC"
    ).fetchall()
    if not rows:
        print("в базе нет пользователей")
        return
    print(f"{'id':>13}  {'@username':<16} {'публичный':<9} {'очки':>6} {'серия':>6}")
    for user_id, username, name, is_public, points, streak in rows:
        mark = "да" if is_public else "нет"
        nick = f"@{username}" if username else "—"
        print(f"{user_id:>13}  {nick:<16} {mark:<9} {points:>6} {streak:>6}")
    print(f"\nвсего: {len(rows)}")


def main() -> None:
    command = sys.argv[1] if len(sys.argv) > 1 else "show"
    if command == "seed":
        seed()
    elif command == "clean":
        clean()
    elif command == "show":
        show()
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
