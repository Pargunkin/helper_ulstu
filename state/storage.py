import json
import sqlite3
import threading
import time

from state.db import DB_PATH

_local = threading.local()


def _get_connection() -> sqlite3.Connection:
    conn = getattr(_local, "conn", None)
    if conn is None:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        _init_tables(conn)
        _local.conn = conn
    return conn


def _init_tables(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS bot_kv (
            namespace TEXT NOT NULL,
            key INTEGER NOT NULL,
            value TEXT NOT NULL DEFAULT '',
            PRIMARY KEY (namespace, key)
        );
        CREATE TABLE IF NOT EXISTS reminders (
            user_id INTEGER NOT NULL,
            id TEXT NOT NULL,
            body TEXT NOT NULL,
            period INTEGER NOT NULL,
            due INTEGER NOT NULL,
            ready INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',
            attempts INTEGER NOT NULL DEFAULT 0,
            version INTEGER NOT NULL DEFAULT 1,
            PRIMARY KEY (user_id, id)
        );
        CREATE INDEX IF NOT EXISTS reminders_list ON reminders(user_id, due);
        CREATE INDEX IF NOT EXISTS reminders_queue ON reminders(status, ready);
        CREATE TABLE IF NOT EXISTS reminder_drafts (
            user_id INTEGER PRIMARY KEY,
            id TEXT NOT NULL,
            payload TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS study_settings (
            user_id INTEGER PRIMARY KEY,
            prefs TEXT NOT NULL,
            revision TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS reminder_auto (
            user_id INTEGER PRIMARY KEY,
            enabled INTEGER NOT NULL DEFAULT 0,
            minutes INTEGER NOT NULL DEFAULT 60 CHECK(minutes BETWEEN 1 AND 1440),
            generation INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS reminder_deletions (
            user_id INTEGER NOT NULL,
            chat_id INTEGER NOT NULL CHECK(chat_id=user_id AND chat_id>0),
            message_id INTEGER NOT NULL CHECK(message_id>0),
            ready INTEGER NOT NULL,
            expires INTEGER NOT NULL,
            attempts INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY(user_id,message_id)
        );
        CREATE INDEX IF NOT EXISTS reminder_deletion_queue ON reminder_deletions(ready);
        CREATE TABLE IF NOT EXISTS reminder_controls (
            user_id INTEGER NOT NULL,
            kind TEXT NOT NULL,
            ref TEXT NOT NULL,
            token TEXT NOT NULL UNIQUE,
            confirmation TEXT,
            message_id INTEGER,
            PRIMARY KEY(user_id,kind,ref)
        );
        CREATE TABLE IF NOT EXISTS study_events (
            user_id INTEGER NOT NULL,
            id TEXT NOT NULL,
            kind TEXT NOT NULL,
            body TEXT NOT NULL,
            due INTEGER NOT NULL,
            ready INTEGER NOT NULL,
            expires INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',
            attempts INTEGER NOT NULL DEFAULT 0,
            version INTEGER NOT NULL DEFAULT 1,
            PRIMARY KEY(user_id,id)
        );
        CREATE INDEX IF NOT EXISTS study_queue ON study_events(status,ready);
        CREATE INDEX IF NOT EXISTS study_expiry ON study_events(expires);
        CREATE TABLE IF NOT EXISTS holiday_settings (
            user_id INTEGER PRIMARY KEY,
            lead INTEGER NOT NULL,
            clock TEXT NOT NULL,
            code TEXT,
            year INTEGER,
            due INTEGER,
            ready INTEGER,
            status TEXT NOT NULL,
            attempts INTEGER NOT NULL DEFAULT 0,
            version INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS holidays_queue ON holiday_settings(status, ready);
        CREATE TABLE IF NOT EXISTS holiday_deliveries (
            user_id INTEGER NOT NULL,
            code TEXT NOT NULL,
            year INTEGER NOT NULL,
            outcome TEXT NOT NULL,
            PRIMARY KEY (user_id, code, year)
        );
        """
    )
    if "baseline" in {row[1] for row in conn.execute("PRAGMA table_info(study_settings)")}:
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            for uid, payload in conn.execute("SELECT user_id,prefs FROM study_settings").fetchall():
                prefs = json.loads(payload)
                prefs.pop("changes", None)
                if not prefs.pop("enabled", True):
                    prefs.update(pairs=False, summary=False)
                conn.execute("UPDATE study_settings SET prefs=?,revision='' WHERE user_id=?",
                             (json.dumps(prefs,ensure_ascii=False),uid))
            conn.execute("DELETE FROM study_events WHERE kind='changes'")
            conn.execute("ALTER TABLE study_settings DROP COLUMN baseline")
    with conn:
        conn.execute("""UPDATE study_settings SET prefs=json_remove(prefs,'$.deadlines'),revision=''
                     WHERE json_type(prefs,'$.deadlines') IS NOT NULL""")
        conn.execute("""UPDATE study_events SET status='cancelled'
                     WHERE kind='deadlines' AND status IN ('active','sending')""")
    if "entities" not in {row[1] for row in conn.execute("PRAGMA table_info(reminders)")}:
        conn.execute("ALTER TABLE reminders ADD COLUMN entities TEXT NOT NULL DEFAULT '[]'")
    conn.commit()


def close_db() -> None:
    conn = getattr(_local, "conn", None)
    if conn is not None:
        conn.close()
        _local.conn = None




class SQLiteDict:

    def __init__(self, namespace: str) -> None:
        self.namespace = namespace

    def _fetchone(self, key: int) -> sqlite3.Row | None:
        return _get_connection().execute(
            "SELECT value FROM bot_kv WHERE namespace = ? AND key = ?",
            (self.namespace, key),
        ).fetchone()


    def get(self, key: int, default=None) -> int | list[int] | None:
        row = self._fetchone(key)
        if row is None:
            return default
        raw = row["value"]
        if raw.startswith("["):
            return json.loads(raw)
        try:
            return int(raw)
        except ValueError:
            return raw

    def __getitem__(self, key: int) -> int | list[int]:
        val = self.get(key)
        if val is None:
            raise KeyError(key)
        return val

    def __contains__(self, key: int) -> bool:
        return self._fetchone(key) is not None


    def __setitem__(self, key: int, value: int | list[int] | bool) -> None:
        serialized = json.dumps(value) if isinstance(value, list) else str(int(value) if isinstance(value, bool) else value)
        conn = _get_connection()
        with conn:
            conn.execute(
                """INSERT INTO bot_kv (namespace, key, value)
                   VALUES (?, ?, ?)
                   ON CONFLICT(namespace, key) DO UPDATE SET value = excluded.value""",
                (self.namespace, key, serialized),
            )

    def keys(self) -> list[int]:
        rows = _get_connection().execute(
            "SELECT key FROM bot_kv WHERE namespace = ?", (self.namespace,)
        ).fetchall()
        return [row["key"] for row in rows]


    def pop(self, key: int, default=None) -> int | list[int] | None:
        val = self.get(key)
        if val is None:
            return default
        conn = _get_connection()
        with conn:
            conn.execute(
                "DELETE FROM bot_kv WHERE namespace = ? AND key = ?",
                (self.namespace, key),
            )
        return val



class JSONSQLiteDict(SQLiteDict):

    def get(self, key: int, default=None):
        row = self._fetchone(key)
        if row is None:
            return default
        try:
            return json.loads(row["value"])
        except (TypeError, ValueError):
            return default

    def __setitem__(self, key: int, value) -> None:
        serialized = json.dumps(value, ensure_ascii=False)
        conn = _get_connection()
        with conn:
            conn.execute(
                """INSERT INTO bot_kv (namespace, key, value)
                   VALUES (?, ?, ?)
                   ON CONFLICT(namespace, key) DO UPDATE SET value = excluded.value""",
                (self.namespace, key, serialized),
            )


last_messages = SQLiteDict("last_messages")
anon_threads = SQLiteDict("anon_threads")
anon_replies = SQLiteDict("anon_replies")
saved_first_messages = SQLiteDict("saved_first_messages")
bell_breaks = SQLiteDict("bell_breaks")
favorite_groups = SQLiteDict("favorite_groups")
anon_created = SQLiteDict("anon_created")
timetable_links = JSONSQLiteDict("timetable_links")


def purge_old_anon(days: int = 30) -> int:
    limit = time.time() - days * 86400
    removed = 0

    tracked = set(anon_created.keys())
    for key in anon_threads.keys():
        if key not in tracked:
            anon_created[key] = int(time.time())

    for key in anon_created.keys():
        created = anon_created.get(key, 0)
        if not isinstance(created, int) or created >= limit:
            continue
        anon_threads.pop(key, None)
        anon_replies.pop(key, None)
        anon_created.pop(key, None)
        removed += 1
    return removed
