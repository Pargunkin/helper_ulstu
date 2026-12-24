import sqlite3
import threading
from datetime import date, datetime, timedelta, timezone

from state.db import DB_PATH

_local = threading.local()

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id      INTEGER PRIMARY KEY,
    username     TEXT,
    display_name TEXT,
    is_public    INTEGER NOT NULL DEFAULT 0,
    onboarded    INTEGER NOT NULL DEFAULT 0,
    points       INTEGER NOT NULL DEFAULT 0,
    streak       INTEGER NOT NULL DEFAULT 0,
    last_day     TEXT,
    created_at   TEXT NOT NULL DEFAULT (date('now'))
);

CREATE TABLE IF NOT EXISTS actions (
    user_id INTEGER NOT NULL,
    day     TEXT NOT NULL,
    action  TEXT NOT NULL,
    count   INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, day, action)
);

CREATE TABLE IF NOT EXISTS once_actions (
    user_id INTEGER NOT NULL,
    action  TEXT NOT NULL,
    PRIMARY KEY (user_id, action)
);

DROP INDEX IF EXISTS idx_users_points;
CREATE INDEX IF NOT EXISTS idx_users_top ON users(points DESC, user_id);
CREATE INDEX IF NOT EXISTS idx_users_streak ON users(streak DESC, points DESC);
CREATE INDEX IF NOT EXISTS idx_actions_day ON actions(day);
"""

ADMIN_USERNAME = "daikuuu"


def _conn() -> sqlite3.Connection:
    conn = getattr(_local, "conn", None)
    if conn is None:
        conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.executescript(SCHEMA)
        existing = {
            row[1] for row in conn.execute("PRAGMA table_info(users)").fetchall()
        }
        for column, definition in (
            ("consent_decided", "INTEGER NOT NULL DEFAULT 0"),
            ("name_custom", "INTEGER NOT NULL DEFAULT 0"),
            ("onboarded", "INTEGER NOT NULL DEFAULT 0"),
        ):
            if column not in existing:
                conn.execute(
                    f"ALTER TABLE users ADD COLUMN {column} {definition}"
                )
                if column == "consent_decided":
                    conn.execute(
                        "UPDATE users SET consent_decided = 1 WHERE is_public = 1"
                    )
                elif column == "onboarded":
                    conn.execute("UPDATE users SET onboarded = 1")
        conn.commit()
        _local.conn = conn
    return conn


def close() -> None:
    conn = getattr(_local, "conn", None)
    if conn is not None:
        conn.close()
        _local.conn = None


SAMARA_TZ = timezone(timedelta(hours=4))


def now() -> datetime:
    return datetime.now(SAMARA_TZ)


def today() -> str:
    return now().date().isoformat()


def touch(user_id: int, username: str | None, display_name: str | None) -> None:
    conn = _conn()
    with conn:
        conn.execute(
            "INSERT INTO users (user_id, username, display_name) VALUES (?, ?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET "
            "username = excluded.username, "
            "display_name = CASE WHEN users.name_custom = 1 "
            "THEN users.display_name "
            "ELSE COALESCE(excluded.display_name, users.display_name) END",
            (user_id, username, display_name),
        )


def get(user_id: int) -> dict | None:
    row = _conn().execute(
        "SELECT user_id, username, display_name, is_public, points, streak, last_day, name_custom "
        "FROM users WHERE user_id = ?",
        (user_id,),
    ).fetchone()
    if row is None:
        return None
    return {
        "user_id": row[0],
        "username": row[1],
        "display_name": row[2],
        "is_public": bool(row[3]),
        "points": row[4],
        "streak": _live_streak(row[5], row[6]),
        "last_day": row[6],
        "name_custom": bool(row[7]),
    }


def set_public(user_id: int, is_public: bool) -> None:
    conn = _conn()
    with conn:
        conn.execute(
            "INSERT INTO users (user_id, is_public, consent_decided) VALUES (?, ?, 1) "
            "ON CONFLICT(user_id) DO UPDATE SET "
            "is_public = excluded.is_public, consent_decided = 1",
            (user_id, int(is_public)),
        )


def consent_decided(user_id: int) -> bool:
    row = _conn().execute(
        "SELECT consent_decided FROM users WHERE user_id = ?", (user_id,)
    ).fetchone()
    return bool(row[0]) if row else False


def set_display_name(user_id: int, name: str) -> None:
    conn = _conn()
    with conn:
        conn.execute(
            "INSERT INTO users (user_id, display_name, name_custom, consent_decided) "
            "VALUES (?, ?, 1, 1) "
            "ON CONFLICT(user_id) DO UPDATE SET "
            "display_name = excluded.display_name, name_custom = 1, consent_decided = 1",
            (user_id, name),
        )


ONBOARDING_NEW = 0
ONBOARDING_DONE = 1
ONBOARDING_WARNED = 2


def onboarding_status(user_id: int) -> int:
    row = _conn().execute(
        "SELECT onboarded FROM users WHERE user_id = ?", (user_id,)
    ).fetchone()
    return row[0] if row else ONBOARDING_NEW


def set_onboarding_status(user_id: int, status: int) -> None:
    conn = _conn()
    with conn:
        conn.execute(
            "INSERT INTO users (user_id, onboarded) VALUES (?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET onboarded = excluded.onboarded",
            (user_id, status),
        )


def _bump_points(conn: sqlite3.Connection, user_id: int, delta: int) -> None:
    conn.execute(
        "UPDATE users SET points = points + ? WHERE user_id = ?",
        (delta, user_id),
    )


def consume(
    user_id: int,
    action: str,
    max_per_day: int = 1,
    day: str | None = None,
) -> bool:
    day = day or today()
    conn = _conn()
    row = conn.execute(
        "SELECT count FROM actions WHERE user_id = ? AND day = ? AND action = ?",
        (user_id, day, action),
    ).fetchone()
    count = row[0] if row else 0
    if count >= max_per_day:
        return False

    with conn:
        conn.execute(
            "INSERT INTO actions (user_id, day, action, count) VALUES (?, ?, ?, 1) "
            "ON CONFLICT(user_id, day, action) DO UPDATE SET count = count + 1",
            (user_id, day, action),
        )
    return True


def refund(user_id: int, action: str, day: str | None = None) -> None:
    day = day or today()
    conn = _conn()
    with conn:
        conn.execute(
            "UPDATE actions SET count = MAX(count - 1, 0) "
            "WHERE user_id = ? AND day = ? AND action = ?",
            (user_id, day, action),
        )


def add_points(user_id: int, points: int) -> None:
    conn = _conn()
    with conn:
        _bump_points(conn, user_id, points)


def set_points(user_id: int, points: int) -> None:
    conn = _conn()
    with conn:
        conn.execute(
            "UPDATE users SET points = ? WHERE user_id = ?",
            (points, user_id),
        )


def set_streak(user_id: int, streak: int) -> None:
    conn = _conn()
    with conn:
        conn.execute(
            "UPDATE users SET streak = ?, last_day = ? WHERE user_id = ?",
            (streak, today() if streak > 0 else None, user_id),
        )


def find_user(target: str) -> dict | None:
    target = target.strip()
    if not target:
        return None
    conn = _conn()
    if target.isdecimal():
        row = conn.execute(
            "SELECT user_id FROM users WHERE user_id = ?", (int(target),)
        ).fetchone()
    else:
        username = target.lstrip("@")
        if not username:
            return None
        row = conn.execute(
            "SELECT user_id FROM users WHERE LOWER(username) = LOWER(?)",
            (username,),
        ).fetchone()
    if row is None:
        return None
    return get(row[0])


def is_admin_username(username: str | None) -> bool:
    return bool(username) and username.lstrip("@").lower() == ADMIN_USERNAME


def can_save(user_id: int, username: str | None = None) -> bool:
    if is_admin_username(username):
        return True
    user = get(user_id)
    if user is None:
        return False
    return user["streak"] >= 3 or user["points"] > 20


def award_once(user_id: int, action: str, points: int) -> int:
    conn = _conn()
    with conn:
        cursor = conn.execute(
            "INSERT OR IGNORE INTO once_actions (user_id, action) VALUES (?, ?)",
            (user_id, action),
        )
        if cursor.rowcount <= 0:
            return 0
        _bump_points(conn, user_id, points)
    return points


def award_limited(
    user_id: int,
    prefix: str,
    key: str,
    points: int,
    daily_limit: int,
    day: str | None = None,
) -> int:
    day = day or today()
    action = f"{prefix}:{key}"
    conn = _conn()
    row = conn.execute(
        "SELECT count FROM actions WHERE user_id = ? AND day = ? AND action = ?",
        (user_id, day, action),
    ).fetchone()
    if row is not None and row[0] > 0:
        return 0
    total = conn.execute(
        "SELECT COALESCE(SUM(count), 0) FROM actions "
        "WHERE user_id = ? AND day = ? AND action LIKE ?",
        (user_id, day, f"{prefix}:%"),
    ).fetchone()[0]
    if total >= daily_limit:
        return 0
    with conn:
        conn.execute(
            "INSERT INTO actions (user_id, day, action, count) VALUES (?, ?, ?, 1) "
            "ON CONFLICT(user_id, day, action) DO UPDATE SET count = count + 1",
            (user_id, day, action),
        )
        _bump_points(conn, user_id, points)
    return points


TIMETABLE_FAVORITE_POINTS = 5
TIMETABLE_SEARCH_POINTS = 2
TIMETABLE_SEARCH_DAILY_LIMIT = 3


def award_timetable_favorite(user_id: int) -> int:
    return award_once(user_id, "timetable_favorite", TIMETABLE_FAVORITE_POINTS)


def award_timetable_search(user_id: int, kind: str, name: str) -> int:
    if kind == "group":
        return award_limited(
            user_id,
            "timetable_group",
            name,
            TIMETABLE_SEARCH_POINTS,
            TIMETABLE_SEARCH_DAILY_LIMIT,
        )
    if kind == "teacher":
        return award_limited(
            user_id,
            "timetable_teacher",
            name,
            TIMETABLE_SEARCH_POINTS,
            TIMETABLE_SEARCH_DAILY_LIMIT,
        )
    return 0


def _live_streak(streak: int, last_day: str | None) -> int:
    if not streak or not last_day:
        return streak or 0
    current = today()
    yesterday = (date.fromisoformat(current) - timedelta(days=1)).isoformat()
    return streak if last_day in (current, yesterday) else 0


def register_day(user_id: int, day: str | None = None) -> tuple[int, int]:
    day = day or today()
    conn = _conn()
    row = conn.execute(
        "SELECT last_day, streak FROM users WHERE user_id = ?", (user_id,)
    ).fetchone()

    if row is not None and row[0] == day:
        return 0, row[1]

    yesterday = (date.fromisoformat(day) - timedelta(days=1)).isoformat()
    previous_day = row[0] if row else None
    previous_streak = row[1] if row else 0

    streak = previous_streak + 1 if previous_day == yesterday else 1
    bonus = min(streak, 7)
    delta = 5 + bonus

    with conn:
        conn.execute(
            "INSERT INTO users (user_id, streak, last_day, points) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET "
            "streak = excluded.streak, "
            "last_day = excluded.last_day, "
            "points = points + excluded.points",
            (user_id, streak, day, delta),
        )
    _cleanup_actions(conn, day)
    return delta, streak


_cleaned_day: str | None = None


def _cleanup_actions(conn: sqlite3.Connection, day: str) -> None:
    global _cleaned_day
    if _cleaned_day == day:
        return
    conn.execute("DELETE FROM actions WHERE day < date(?, '-3 day')", (day,))
    conn.commit()
    _cleaned_day = day


def rank(user_id: int) -> int | None:
    conn = _conn()
    row = conn.execute(
        "SELECT points, user_id FROM users WHERE user_id = ?", (user_id,)
    ).fetchone()
    if row is None:
        return None
    points, uid = row[0], row[1]
    ahead = conn.execute(
        "SELECT COUNT(*) FROM users "
        "WHERE points > ? OR (points = ? AND user_id < ?)",
        (points, points, uid),
    ).fetchone()[0]
    return ahead + 1


def has_unlimited(user_id: int) -> bool:
    conn = _conn()
    row = conn.execute(
        "SELECT points, streak, last_day FROM users WHERE user_id = ?",
        (user_id,),
    ).fetchone()
    if row is None:
        return False

    points, raw_streak, last_day = row
    if points > 0:
        ahead = conn.execute(
            "SELECT COUNT(*) FROM users "
            "WHERE points > ? OR (points = ? AND user_id < ?)",
            (points, points, user_id),
        ).fetchone()[0]
        if ahead == 0:
            return True

    streak = _live_streak(raw_streak, last_day)
    if streak <= 0:
        return False

    today_str = today()
    yesterday = (date.fromisoformat(today_str) - timedelta(days=1)).isoformat()
    best = conn.execute(
        "SELECT MAX(streak) FROM users "
        "WHERE streak > 0 AND last_day IN (?, ?)",
        (today_str, yesterday),
    ).fetchone()[0]
    return best is not None and streak >= best


def top(limit: int, offset: int = 0) -> list[dict]:
    rows = _conn().execute(
        "SELECT user_id, username, display_name, points, streak, is_public, last_day, name_custom "
        "FROM users WHERE points > 0 "
        "ORDER BY points DESC, user_id ASC LIMIT ? OFFSET ?",
        (limit, offset),
    ).fetchall()
    return [
        {
            "user_id": r[0],
            "username": r[1],
            "display_name": r[2],
            "points": r[3],
            "streak": _live_streak(r[4], r[6]),
            "is_public": bool(r[5]),
            "name_custom": bool(r[7]),
        }
        for r in rows
    ]


def top_by_streak() -> dict | None:
    today_str = today()
    yesterday = (date.fromisoformat(today_str) - timedelta(days=1)).isoformat()
    row = _conn().execute(
        "SELECT user_id, username, display_name, points, streak, is_public, last_day, name_custom "
        "FROM users WHERE streak > 0 AND last_day IN (?, ?) "
        "ORDER BY streak DESC, points DESC, user_id ASC LIMIT 1",
        (today_str, yesterday),
    ).fetchone()
    if row is None:
        return None
    return {
        "user_id": row[0],
        "username": row[1],
        "display_name": row[2],
        "points": row[3],
        "streak": row[4],
        "is_public": bool(row[5]),
        "name_custom": bool(row[7]),
    }


def ranked_count() -> int:
    return _conn().execute(
        "SELECT COUNT(*) FROM users WHERE points > 0"
    ).fetchone()[0]


def award_section(
    user_id: int,
    section: str,
    points: int = 1,
    daily_cap: int = 10,
    day: str | None = None,
) -> int:
    day = day or today()
    conn = _conn()
    action = f"section:{section}"

    row = conn.execute(
        "SELECT count FROM actions WHERE user_id = ? AND day = ? AND action = ?",
        (user_id, day, action),
    ).fetchone()
    if row is not None and row[0] > 0:
        return 0

    total = conn.execute(
        "SELECT COALESCE(SUM(count), 0) FROM actions "
        "WHERE user_id = ? AND day = ? AND action LIKE 'section:%'",
        (user_id, day),
    ).fetchone()[0]
    if total >= daily_cap:
        return 0

    with conn:
        conn.execute(
            "INSERT INTO actions (user_id, day, action, count) VALUES (?, ?, ?, 1) "
            "ON CONFLICT(user_id, day, action) DO UPDATE SET count = count + 1",
            (user_id, day, action),
        )
        _bump_points(conn, user_id, points)
    return points


SECTION_PREFIXES = (
    ("docs", ("menu_docs", "docs_")),
    ("resources", ("menu_resources", "student_software", "student_center")),
    ("site", ("student_site", "site_")),
    ("map", ("menu_navigation", "student_map", "map_")),
    ("faq", ("menu_faq", "faq_")),
    ("tools", ("menu_tools", "tool_", "student_bell", "bell_")),
    ("student", ("menu_student", "student_sport", "student_scholarship")),
)


def section_for(callback_data: str | None) -> str | None:
    if not callback_data:
        return None
    for section, prefixes in SECTION_PREFIXES:
        for prefix in prefixes:
            if callback_data == prefix or callback_data.startswith(prefix):
                return section
    return None
