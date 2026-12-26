import asyncio
import logging
import re
from contextlib import contextmanager
from datetime import date, datetime, time, timedelta
from html import escape

from aiogram.exceptions import (
    TelegramAPIError,
    TelegramNetworkError,
    TelegramRetryAfter,
    TelegramServerError,
)

from data.reminders import texts as t
from services import reputation
from state.storage import _get_connection

MAX_TEXT = 300
MAX_ACTIVE = 50
PAGE_SIZE = 5
BATCH = 20
MAX_ATTEMPTS = 4
DAY = 86400
LEASE = 120
PERSONAL = "reminders"
HOLIDAY = "holiday_settings"


@contextmanager
def transaction():
    with _get_connection() as db:
        db.execute("BEGIN IMMEDIATE")
        yield db


def parse_date(value):
    if re.fullmatch(r"[0-9]{2}\.[0-9]{2}\.[0-9]{4}", value):
        try:
            day, month, year = map(int, value.split("."))
            result = date(year, month, day)
            if result >= reputation.now().date() and year < 9999:
                return result
        except ValueError:
            pass
    return None


def valid_clock(value):
    return bool(re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", value))


def timestamp(day, clock):
    return int(
        datetime.combine(
            day, time.fromisoformat(clock), reputation.SAMARA_TZ
        ).timestamp()
    )


def local(due):
    return datetime.fromtimestamp(due, reputation.SAMARA_TZ)


def when(due):
    return local(due).strftime("%d.%m.%Y в %H:%M")


def personal(uid, key=None):
    if key is None:
        return (
            _get_connection()
            .execute(
                "SELECT * FROM reminders WHERE user_id=? ORDER BY due,id LIMIT ?",
                (uid, MAX_ACTIVE),
            )
            .fetchall()
        )
    return (
        _get_connection()
        .execute("SELECT * FROM reminders WHERE user_id=? AND id=?", (uid, key))
        .fetchone()
    )


def save(uid, key, body, due, period, version=0):
    body = body.strip()
    if not 0 < len(body) <= MAX_TEXT or period not in t.PERIODS:
        return "invalid"
    with transaction() as db:
        if due <= reputation.now().timestamp():
            return "past"
        if version:
            changed = db.execute(
                """UPDATE reminders SET body=?,due=?,ready=?,period=?,attempts=0,version=version+1
                WHERE user_id=? AND id=? AND version=? AND status='active'""",
                (body, due, due, period, uid, key, version),
            )
        else:
            count = db.execute(
                "SELECT COUNT(*) FROM reminders WHERE user_id=?", (uid,)
            ).fetchone()[0]
            if count >= MAX_ACTIVE:
                return "limit"
            changed = db.execute(
                "INSERT OR IGNORE INTO reminders(user_id,id,body,due,ready,period) VALUES(?,?,?,?,?,?)",
                (uid, key, body, due, due, period),
            )
        return "saved" if changed.rowcount else "stale"


def remove(uid, key, version):
    with transaction() as db:
        return bool(
            db.execute(
                "DELETE FROM reminders WHERE user_id=? AND id=? AND version=? AND status='active'",
                (uid, key, version),
            ).rowcount
        )


def settings(uid):
    row = (
        _get_connection()
        .execute("SELECT * FROM holiday_settings WHERE user_id=?", (uid,))
        .fetchone()
    )
    return dict(row) if row else dict(status="off", lead=1, clock="09:00", version=0)


def holiday_date(code, year):
    month, day, _ = t.HOLIDAYS[code]
    return date(year, month, day)


def upcoming(uid, lead, clock, now):
    delivered = set(
        map(
            tuple,
            _get_connection().execute(
                "SELECT code,year FROM holiday_deliveries WHERE user_id=? AND year>=?",
                (uid, now.year),
            ),
        )
    )
    for year in range(now.year, now.year + 3):
        for code in t.HOLIDAYS:
            due = timestamp(holiday_date(code, year) - timedelta(days=lead), clock)
            if due > now.timestamp() and (code, year) not in delivered:
                return code, year, due
    raise ValueError("No upcoming holiday")


def schedule(db, uid, lead, clock, version, event):
    code, year, due = event or (None, None, None)
    db.execute(
        """INSERT INTO holiday_settings(user_id,lead,clock,version,code,year,due,ready,status)
        VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET
        lead=excluded.lead,clock=excluded.clock,version=excluded.version,code=excluded.code,
        year=excluded.year,due=excluded.due,ready=excluded.ready,status=excluded.status,attempts=0""",
        (
            uid,
            lead,
            clock,
            version + 1,
            code,
            year,
            due,
            due,
            "active" if event else "off",
        ),
    )


def configure(uid, lead, clock, version, event):
    if lead not in t.LEADS or not valid_clock(clock):
        return False
    with transaction() as db:
        current = settings(uid)
        if current["version"] != version:
            return False
        if event is None:
            lead, clock = current["lead"], current["clock"]
        elif event != upcoming(uid, lead, clock, reputation.now()):
            return False
        schedule(db, uid, lead, clock, version, event)
        return True


def notification(table, row, now):
    if table == PERSONAL:
        return t.NOTICE.format(
            delay=t.DELAY if now.timestamp() - row["due"] >= 60 else "",
            body=escape(row["body"]),
            when=when(row["due"]),
        )
    day = holiday_date(row["code"], row["year"])
    days = (day - now.date()).days
    return t.HOLIDAY_NOTICE.format(
        name=t.HOLIDAYS[row["code"]][2],
        date=day.strftime("%d.%m.%Y"),
        left=t.DAYS_LEFT.format(days) if days else t.TODAY,
    )


def identity(table, row):
    if table == PERSONAL:
        return "user_id=? AND id=? AND due=? AND version=?", (
            row["user_id"],
            row["id"],
            row["due"],
            row["version"],
        )
    return "user_id=? AND code=? AND year=? AND version=?", (
        row["user_id"],
        row["code"],
        row["year"],
        row["version"],
    )


def advance(db, table, row, now, outcome):
    uid = row["user_id"]
    where, args = identity(table, row)
    if table == PERSONAL:
        step = row["period"] * DAY
        if not step or outcome == "failed":
            db.execute(f"DELETE FROM reminders WHERE {where}", args)
        else:
            elapsed = max(0, int(now.timestamp()) - row["due"])
            due = row["due"] + (elapsed // step + 1) * step
            db.execute(
                f"""UPDATE reminders SET due=?,ready=?,status='active',attempts=0,
                version=version+1 WHERE {where}""",
                (due, due, *args),
            )
    else:
        db.execute(
            """UPDATE holiday_deliveries SET outcome=?
            WHERE user_id=? AND code=? AND year=?""",
            (outcome, *args[:3]),
        )
        if db.execute(f"SELECT 1 FROM holiday_settings WHERE {where}", args).fetchone():
            lead, clock = row["lead"], row["clock"]
            event = None if outcome == "failed" else upcoming(uid, lead, clock, now)
            schedule(db, uid, lead, clock, row["version"], event)


def next_row(db, table, stamp):
    return db.execute(
        f"""SELECT * FROM {table} WHERE status='active' AND ready<=?
        UNION ALL SELECT * FROM {table} WHERE status='sending' AND ready<=?
        ORDER BY ready LIMIT 1""",
        (stamp, stamp),
    ).fetchone()


def claim(table):
    now = reputation.now()
    stamp = int(now.timestamp())
    if not next_row(_get_connection(), table, stamp):
        return None
    with transaction() as db:
        row = next_row(db, table, stamp)
        if not row:
            return None
        if row["status"] == "sending":
            advance(db, table, row, now, "unknown")
            return False
        expired = (
            stamp - row["due"] > DAY
            if table == PERSONAL
            else holiday_date(row["code"], row["year"]) < now.date()
        )
        if expired:
            advance(db, table, row, now, "expired")
            return False
        where, args = identity(table, row)
        if table == HOLIDAY:
            if not db.execute(
                """INSERT OR IGNORE INTO holiday_deliveries(user_id,code,year,outcome)
                VALUES(?,?,?,'unknown')""",
                args[:3],
            ).rowcount:
                advance(db, table, row, now, "unknown")
                return False
        db.execute(
            f"UPDATE {table} SET status='sending',ready=? WHERE {where}",
            (stamp + LEASE, *args),
        )
        return row


def finish(table, row, outcome, delay=0):
    now = reputation.now()
    where, args = identity(table, row)
    with transaction() as db:
        if outcome == "retry" and row["attempts"] + 1 < MAX_ATTEMPTS:
            changed = db.execute(
                f"""UPDATE {table} SET status='active',attempts=attempts+1,ready=?
                WHERE {where} AND status='sending'""",
                (int(now.timestamp()) + delay, *args),
            )
            if table == HOLIDAY and changed.rowcount:
                db.execute(
                    "DELETE FROM holiday_deliveries WHERE user_id=? AND code=? AND year=?",
                    args[:3],
                )
        else:
            advance(db, table, row, now, "exhausted" if outcome == "retry" else outcome)


async def dispatch(bot):
    for _ in range(BATCH):
        idle = True
        for table in (PERSONAL, HOLIDAY):
            row = claim(table)
            if row is None:
                continue
            idle = False
            if row is False:
                continue
            try:
                await bot.send_message(
                    row["user_id"],
                    notification(table, row, reputation.now()),
                    disable_web_page_preview=True,
                    request_timeout=30,
                )
            except TelegramRetryAfter as exc:
                delay = int(exc.retry_after) + 1
                finish(table, row, "retry", delay)
                return delay
            except TimeoutError:
                finish(table, row, "unknown")
            except (TelegramNetworkError, TelegramServerError) as exc:
                if (
                    isinstance(exc.__cause__, TimeoutError)
                    or "timeout" in exc.message.lower()
                ):
                    finish(table, row, "unknown")
                else:
                    finish(table, row, "retry", 30 * 2 ** row["attempts"])
            except TelegramAPIError:
                finish(table, row, "failed")
            else:
                finish(table, row, "sent")
        if idle:
            return 20
        await asyncio.sleep(0.1)
    return 1


async def run(bot):
    while True:
        try:
            delay = await dispatch(bot)
        except Exception as error:
            logging.error("Reminder scheduler: %s", type(error).__name__)
            delay = 20
        await asyncio.sleep(delay)


def detail(item):
    return t.DETAIL.format(
        when(item["due"]), t.PERIODS[item["period"]], escape(item["body"])
    )


def holiday_view(uid, draft, options):
    current = settings(uid)
    enabled = current["status"] != "off"
    options.update(enabled=enabled, lead=draft["lead"])
    event = upcoming(uid, draft["lead"], draft["clock"], reputation.now())
    draft["event"] = event
    code, year, due = event
    text = t.NEXT.format(
        t.HOLIDAYS[code][2], holiday_date(code, year).strftime("%d.%m.%Y"), when(due)
    )
    if not enabled:
        text = t.IF_ENABLED.format(text)
    elif (draft["lead"], draft["clock"]) != (current["lead"], current["clock"]):
        text = t.CHANGE.format(text)
    return t.HOLIDAY.format(
        t.ON if enabled else t.OFF, t.LEADS[draft["lead"]], draft["clock"], text
    )


def render(uid, draft, options):
    screen = draft["screen"]
    if screen == "home":
        items = personal(uid)
        if items:
            item = dict(items[0])
            body = " ".join(item["body"].split())
            item["body"] = body[:90] + ("…" if len(body) > 90 else "")
            nearest = t.NEAREST.format(detail(item))
        else:
            nearest = t.EMPTY
        return t.HOME.format(
            nearest, t.OFF if settings(uid)["status"] == "off" else t.ON
        )
    if screen == "list":
        items = personal(uid)
        pages = max(1, (len(items) + PAGE_SIZE - 1) // PAGE_SIZE)
        page = draft["page"] = min(max(draft.get("page", 0), 0), pages - 1)
        subset = items[page * PAGE_SIZE : (page + 1) * PAGE_SIZE]
        draft["keys"] = [(r["id"], r["version"]) for r in subset]
        labels = []
        for item in subset:
            label = " ".join(item["body"].split())
            labels.append(
                local(item["due"]).strftime("%d.%m %H:%M · ")
                + label[:26]
                + ("…" if len(label) > 26 else "")
            )
        options.update(items=labels, page=page, pages=pages)
        return (
            t.LIST.format(len(items), MAX_ACTIVE, page + 1, pages) if items else t.EMPTY
        )
    if screen == "holidays":
        return holiday_view(uid, draft, options)
    if screen == "holiday_time":
        return t.HOLIDAY_TIME
    if screen == "text":
        return t.TEXT.format(MAX_TEXT)
    if screen == "date":
        return t.DATE
    if screen == "time":
        return t.TIME.format(draft["day"].strftime("%d.%m.%Y"))
    if screen == "repeat":
        options["period"] = draft["period"]
        return t.REPEAT.format(when(draft["due"]))
    return {"card": t.CARD, "delete": t.DELETE, "preview": t.PREVIEW}[screen].format(
        detail(draft)
    )


def error_text(error):
    return t.ERRORS[error].format(
        {
            "invalid": MAX_TEXT,
            "limit": MAX_ACTIVE,
            "date": reputation.now().strftime("%d.%m.%Y"),
        }.get(error)
    )
