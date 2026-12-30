import asyncio
from secrets import choice, token_hex
import json
import logging
import re
from contextlib import contextmanager
from datetime import date, datetime, time, timedelta
from html import escape

from aiogram.types import MessageEntity
from aiogram.utils.text_decorations import HtmlDecoration
from aiogram.exceptions import (
    TelegramBadRequest,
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
STUDY = "study_events"
WIZARD = {
    "text",
    "date",
    "year",
    "month",
    "day",
    "time",
    "repeat",
    "preview",
}


class ReminderHTML(HtmlDecoration):
    def custom_emoji(self, value, custom_emoji_id):
        return t.CUSTOM_EMOJI.format(emoji_id=custom_emoji_id, value=value)

    def link(self, value, link):
        return t.LINK.format(url=escape(link), value=value)

    def pre_language(self, value, language):
        return t.LANGUAGE_BLOCK.format(language=escape(language), value=value)


def formatted(body, entities, quoted=False):
    supported = {
        "bold",
        "italic",
        "underline",
        "strikethrough",
        "spoiler",
        "code",
        "pre",
        "text_link",
        "custom_emoji",
        "blockquote",
        "expandable_blockquote",
    }
    spans = []
    try:
        for raw in json.loads(entities):
            entity = MessageEntity.model_validate(raw)
            if entity.type not in supported or (
                quoted and entity.type.endswith("blockquote")
            ):
                continue
            if entity.type == "custom_emoji" and not re.fullmatch(
                "[0-9]+", entity.custom_emoji_id or ""
            ):
                continue
            if entity.type == "text_link" and not re.match(
                r"^(?:https?://|tg://|mailto:)", entity.url or "", re.I
            ):
                continue
            spans.append(entity)
        spans.sort(key=lambda e: (e.offset, -e.length))
        return ReminderHTML().unparse(body, spans)
    except (ValueError, TypeError, UnicodeError, RecursionError):
        return escape(body)


def load_draft(uid):
    row = (
        _get_connection()
        .execute("SELECT payload FROM reminder_drafts WHERE user_id=?", (uid,))
        .fetchone()
    )
    if row:
        draft = json.loads(row[0])
        if draft.get("deadline") or draft.get("version") or not draft.get("body"):
            return None
        if "date_path" in draft:
            path = [
                entry[0] if isinstance(entry, list) else entry
                for entry in draft["date_path"]
            ]
            if draft["screen"] == "ambiguous":
                draft["screen"] = draft["history"].pop()
                path.pop()
            for index in reversed(range(len(draft["history"]))):
                if draft["history"][index] == "ambiguous":
                    path.pop(index - draft["history"].index("date"))
                    draft["history"].pop(index)
            draft["date_path"] = path
            draft.pop("number", None)
        if "parts" not in draft:
            draft["parts"] = {k: draft[k] for k in ("year", "month") if k in draft}
        if "day" in draft:
            draft["day"] = date.fromisoformat(draft["day"])
        return draft


def remember(uid, draft):
    if draft.get("version") or not draft.get("body"):
        return
    payload = {
        k: v for k, v in draft.items() if k not in ("allowed", "keys", "choices")
    }
    with transaction() as db:
        db.execute(
            """INSERT INTO reminder_drafts VALUES(?,?,?) ON CONFLICT(user_id)
            DO UPDATE SET payload=excluded.payload WHERE id=excluded.id OR json_extract(reminder_drafts.payload,'$.deadline')=1""",
            (uid, draft["key"], json.dumps(payload, ensure_ascii=False, default=str)),
        )


def start_wizard(uid, key=None, version=0):
    with transaction() as db:
        if version:
            item = personal(uid, key)
            if not item or item["version"] != version or item["status"] != "active":
                return "stale"
        elif len(personal(uid)) >= MAX_ACTIVE:
            return "limit"
        db.execute(
            "DELETE FROM reminder_drafts WHERE user_id=? AND COALESCE(json_extract(payload,'$.deadline'),0)=0",
            (uid,),
        )


def discard(db, uid, key):
    return db.execute(
        "DELETE FROM reminder_drafts WHERE user_id=? AND id=?", (uid, key)
    ).rowcount


@contextmanager
def transaction():
    with _get_connection() as db:
        db.execute("BEGIN IMMEDIATE")
        yield db


def possible(parts):
    today = reputation.now().date()
    years = (parts["year"],) if "year" in parts else range(today.year, today.year + 9)
    months = (parts["month"],) if "month" in parts else range(1, 13)
    for year in years:
        if not today.year <= year < 9999:
            continue
        for month in months:
            try:
                if "day" in parts:
                    if date(year, month, parts["day"]) >= today:
                        return True
                elif 1 <= month <= 12 and (year, month) >= (today.year, today.month):
                    return True
            except ValueError:
                continue
    return False


def parse_date(value):
    if re.fullmatch(r"[0-9]{4}\.[0-9]{2}\.[0-9]{2}", value):
        value = ".".join(reversed(value.split(".")))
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
    return bool(
        re.fullmatch(r"(?:[01]?[0-9]|2[0-3]):[0-5][0-9](?::[0-5][0-9])?", value)
    )


def parse_clock(value):
    if valid_clock(value):
        return "0" + value if value[1] == ":" else value
    return None


def timestamp(day, clock):
    if len(clock) in (4, 7):
        clock = parse_clock(clock)
        if clock is None:
            raise ValueError("Invalid clock")
    return int(
        datetime.combine(
            day, time.fromisoformat(clock), reputation.SAMARA_TZ
        ).timestamp()
    )


def local(due):
    return datetime.fromtimestamp(due, reputation.SAMARA_TZ)


def display_clock(moment):
    return moment.strftime(t.TIME_SECONDS_FORMAT if moment.second else t.TIME_FORMAT)


def clock_option(clock):
    parts = (clock or "").split(":")
    return (
        len(parts) in (2, 3)
        and parts[1] == "00"
        and (len(parts) == 2 or parts[2] == "00")
    )


def when(due):
    moment = local(due)
    return t.DATE_TIME.format(
        date=moment.strftime(t.DATE_FORMAT), clock=display_clock(moment)
    )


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


def save(uid, key, body, due, period, version=0, entities="[]"):
    if not body.strip() or not 0 < len(body) <= MAX_TEXT or period not in t.PERIODS:
        return "invalid"
    with transaction() as db:
        if due <= reputation.now().timestamp():
            return "past"
        if version:
            changed = db.execute(
                """UPDATE reminders SET body=?,entities=?,due=?,ready=?,period=?,attempts=0,version=version+1
                WHERE user_id=? AND id=? AND version=? AND status='active'""",
                (body, entities, due, due, period, uid, key, version),
            )
        else:
            count = db.execute(
                "SELECT COUNT(*) FROM reminders WHERE user_id=?", (uid,)
            ).fetchone()[0]
            if count >= MAX_ACTIVE:
                return "limit"
            changed = db.execute(
                "INSERT OR IGNORE INTO reminders(user_id,id,body,entities,due,ready,period) VALUES(?,?,?,?,?,?,?)",
                (uid, key, body, entities, due, due, period),
            )
        if changed.rowcount:
            revoke(db, uid, "personal", key)
            if not version:
                discard(db, uid, key)
            return "saved"
        return "stale"


def remove(uid, key, version):
    with transaction() as db:
        deleted = db.execute(
            "DELETE FROM reminders WHERE user_id=? AND id=? AND version=? AND status='active'",
            (uid, key, version),
        )
        if deleted.rowcount:
            revoke(db, uid, "personal", key)
        return bool(deleted.rowcount)


def settings(uid):
    row = (
        _get_connection()
        .execute("SELECT * FROM holiday_settings WHERE user_id=?", (uid,))
        .fetchone()
    )
    return dict(row) if row else dict(status="off", lead=1, clock="09:00", version=0)


def orthodox_easter(year):
    a = year % 4
    b = year % 7
    c = year % 19
    d = (19 * c + 15) % 30
    e = (2 * a + 4 * b - d + 34) % 7
    month = (d + e + 114) // 31
    day = ((d + e + 114) % 31) + 1
    shift = year // 100 - year // 400 - 2
    return date(year, month, day) + timedelta(days=shift)


def holiday_date(code, year):
    if code == "easter":
        return orthodox_easter(year)
    if code == "maslenitsa":
        return orthodox_easter(year) - timedelta(days=55)
    if code == "trinity":
        return orthodox_easter(year) + timedelta(days=49)
    if code == "city_day":
        first = date(year, 9, 1)
        return first + timedelta(days=(6 - first.weekday()) % 7 + 7)
    if code == "fathers_day":
        first = date(year, 10, 1)
        return first + timedelta(days=(6 - first.weekday()) % 7 + 14)
    if code == "mothers_day":
        last = date(year, 11, 30)
        return last - timedelta(days=(last.weekday() + 1) % 7)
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
    best = None
    for year in range(now.year, now.year + 3):
        for code in t.HOLIDAYS:
            due = timestamp(holiday_date(code, year) - timedelta(days=lead), clock)
            if due >= now.timestamp() and (code, year) not in delivered:
                if best is None or due < best[2]:
                    best = (code, year, due)
    if best is None:
        raise ValueError("No upcoming holiday")
    return best


def schedule(db, uid, lead, clock, version, event):
    if not event:
        revoke(db, uid, "holiday")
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
    clock = parse_clock(clock)
    if lead not in t.LEADS or not clock:
        return False
    with transaction() as db:
        current = settings(uid)
        if current["version"] != version:
            return False
        if event is not None and event != upcoming(uid, lead, clock, reputation.now()):
            return False
        if current["lead"] != lead or current["clock"] != clock:
            revoke(db, uid, "holiday")
        schedule(db, uid, lead, clock, version, event)
        return True


def calendar_label(day):
    return t.CALENDAR_LABEL.format(day=day.day, month=t.GENITIVE[day.month - 1])


def notification(table, row, now):
    if table == STUDY:
        from services.study_reminders import queued_alert

        return queued_alert(row)
    if table == PERSONAL:
        due = local(row["due"])
        return t.NOTICE.format(
            delay=t.DELAY if now.timestamp() - row["due"] >= 60 else "",
            body=formatted(row["body"], row["entities"]),
            date=calendar_label(due),
            clock=display_clock(due),
        )
    day = holiday_date(row["code"], row["year"])
    days = (day - now.date()).days
    return t.HOLIDAY_NOTICE.format(
        icon=choice(t.HOLIDAY_EMOJIS),
        name=t.HOLIDAYS[row["code"]][2],
        fact=t.HOLIDAY_FACTS[row["code"]],
        date=day.strftime(t.DATE_FORMAT),
        left=t.DAYS_LEFT.format(
            t.DAY_COUNT.format(
                count=days, unit=t.DAY_FORMS[0 if days == 1 else 1 if days < 5 else 2]
            )
        )
        if days
        else t.TODAY,
    )


def identity(table, row):
    if table in (PERSONAL, STUDY):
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
    if table == STUDY:
        db.execute(f"UPDATE study_events SET status='done',body='' WHERE {where}", args)
        if outcome == "failed":
            from services import study_reminders as study

            prefs = study.settings(uid)
            kind = row["kind"]
            prefs[kind] = False
            revoke(db, uid, kind)
            study.rebuild(db, uid, prefs)
        return
    if table == PERSONAL:
        step = row["period"] * DAY
        if not step or outcome == "failed":
            if db.execute(f"DELETE FROM reminders WHERE {where}", args).rowcount:
                revoke(db, uid, "personal", row["id"])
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
            stamp >= row["expires"]
            if table == STUDY
            else stamp - row["due"] > DAY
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


def invalid_markup(exc):
    return any(
        fragment in exc.message.lower()
        for fragment in (
            "parse entities",
            "custom emoji",
            "entity bounds",
            "invalid entity",
            "wrong http url",
        )
    )


def revoke(db, uid, kind, ref=""):
    db.execute(
        "DELETE FROM reminder_controls WHERE user_id=? AND kind=? AND ref=?",
        (uid, kind, ref),
    )


def controls(table, row):
    from services.keyboards import get_notification_keyboard

    uid = row["user_id"]
    if table == PERSONAL:
        if not row["period"]:
            return get_notification_keyboard()
        kind, ref = "personal", row["id"]
    else:
        kind, ref = ("holiday" if table == HOLIDAY else row["kind"]), ""
    with transaction() as db:
        db.execute(
            "INSERT OR IGNORE INTO reminder_controls(user_id,kind,ref,token) VALUES(?,?,?,?)",
            (uid, kind, ref, token_hex(12)),
        )
        token = db.execute(
            "SELECT token FROM reminder_controls WHERE user_id=? AND kind=? AND ref=?",
            (uid, kind, ref),
        ).fetchone()[0]
    return get_notification_keyboard(token)


def notification_action(uid, token):
    from services import study_reminders as study

    with transaction() as db:
        row = db.execute(
            "SELECT kind,ref FROM reminder_controls WHERE user_id=? AND token=?",
            (uid, token),
        ).fetchone()
        if not row:
            return False
        kind, ref = row
        if kind == "personal":
            if not db.execute(
                "DELETE FROM reminders WHERE user_id=? AND id=? AND period>0",
                (uid, ref),
            ).rowcount:
                return False
        elif kind == "holiday":
            p = settings(uid)
            if p["status"] == "off":
                return False
            schedule(db, uid, p["lead"], p["clock"], p["version"], None)
        elif kind in ("pairs", "summary"):
            p = study.settings(uid)
            if not p[kind]:
                return False
            p[kind] = False
            study.rebuild(db, uid, p)
        else:
            return None
        revoke(db, uid, kind, ref)
        return True


def auto_settings(uid):
    row = (
        _get_connection()
        .execute("SELECT * FROM reminder_auto WHERE user_id=?", (uid,))
        .fetchone()
    )
    return dict(row) if row else dict(enabled=False, minutes=60, generation=0)


def configure_auto(uid, enabled=None, minutes=None):
    if minutes is not None and not 1 <= minutes <= 1440:
        return "minutes"
    with transaction() as db:
        current = auto_settings(uid)
        if enabled is None:
            enabled = current["enabled"]
        minutes = minutes if minutes is not None else current["minutes"]
        changed = enabled != current["enabled"]
        db.execute(
            """INSERT INTO reminder_auto VALUES(?,?,?,?)
            ON CONFLICT(user_id) DO UPDATE SET enabled=excluded.enabled,
            minutes=excluded.minutes,generation=excluded.generation""",
            (uid, enabled, minutes, current["generation"] + changed),
        )
        if not enabled:
            db.execute("DELETE FROM reminder_deletions WHERE user_id=?", (uid,))
    if changed:
        return "auto_enabled" if enabled else "auto_disabled"


def queue_deletion(uid, prefs, message):
    if (
        not prefs["enabled"]
        or message.chat.id != uid
        or message.chat.type != "private"
        or message.message_id <= 0
    ):
        return
    sent = int(message.date.timestamp())
    with transaction() as db:
        db.execute(
            """INSERT OR IGNORE INTO reminder_deletions(user_id,chat_id,message_id,ready,expires)
            SELECT user_id,user_id,?,?,? FROM reminder_auto
            WHERE user_id=? AND enabled=1 AND generation=?""",
            (
                message.message_id,
                sent + prefs["minutes"] * 60,
                sent + 2 * DAY,
                uid,
                prefs["generation"],
            ),
        )


async def delete_due(bot):
    for _ in range(BATCH):
        stamp = int(reputation.now().timestamp())
        db = _get_connection()
        row = db.execute(
            "SELECT * FROM reminder_deletions WHERE ready<=? ORDER BY ready LIMIT 1",
            (stamp,),
        ).fetchone()
        if not row:
            break
        uid, mid = row["user_id"], row["message_id"]
        key = uid, mid, row["ready"]
        with transaction() as db:
            if not db.execute(
                """UPDATE reminder_deletions SET ready=?
                    WHERE user_id=? AND message_id=? AND ready=?""",
                (stamp + LEASE, *key),
            ).rowcount:
                continue
        retry = None
        if stamp < row["expires"] and uid == row["chat_id"]:
            try:
                await bot.delete_message(
                    chat_id=uid, message_id=mid, request_timeout=30
                )
            except TelegramRetryAfter as exc:
                retry = RetryDelay(int(exc.retry_after) + 1)
            except (TimeoutError, TelegramNetworkError, TelegramServerError):
                retry = 30 * 2 ** row["attempts"]
            except TelegramAPIError:
                pass
        with transaction() as db:
            if (
                retry
                and row["attempts"] + 1 < MAX_ATTEMPTS
                and stamp + retry < row["expires"]
            ):
                db.execute(
                    """UPDATE reminder_deletions SET ready=?,attempts=attempts+1
                    WHERE user_id=? AND message_id=?""",
                    (stamp + retry, uid, mid),
                )
            else:
                db.execute(
                    "DELETE FROM reminder_deletions WHERE user_id=? AND message_id=?",
                    (uid, mid),
                )
        if isinstance(retry, RetryDelay):
            return retry


async def deliver(bot, table, row):
    prefs = auto_settings(row["user_id"])
    now = reputation.now()
    options = {
        "disable_web_page_preview": True,
        "request_timeout": 30,
        "reply_markup": controls(table, row),
    }
    effect_id = t.HOLIDAY_EFFECTS.get(row["code"]) if table == HOLIDAY else None
    if effect_id:
        options["message_effect_id"] = effect_id
    try:
        message = await bot.send_message(
            row["user_id"], notification(table, row, now), **options
        )
    except TelegramBadRequest as exc:
        if (
            "premium_account_required" in exc.message.lower()
            and options.pop("message_effect_id", None)
        ):
            message = await bot.send_message(
                row["user_id"], notification(table, row, now), **options
            )
        elif table == PERSONAL and invalid_markup(exc) and row["entities"] != "[]":
            plain = dict(row, entities="[]")
            message = await bot.send_message(
                row["user_id"], notification(table, plain, now), **options
            )
        else:
            raise

    queue_deletion(row["user_id"], prefs, message)


async def dispatch(bot):
    from services.study_reminders import refresh

    pause = await delete_due(bot)
    if pause:
        return pause
    try:
        await refresh()
        tables = (PERSONAL, HOLIDAY, STUDY)
    except (ValueError, TypeError, KeyError, IndexError) as error:
        logging.warning("Study cache: %s", type(error).__name__)
        tables = (PERSONAL, HOLIDAY)
    for _ in range(BATCH):
        idle = True
        for table in tables:
            row = claim(table)
            if row is None:
                continue
            idle = False
            if row is False:
                continue
            try:
                await deliver(bot, table, row)
            except TelegramRetryAfter as exc:
                delay = int(exc.retry_after) + 1
                finish(table, row, "retry", delay)
                return RetryDelay(delay)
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
            return next_delay(tables)
        await asyncio.sleep(0.15)
    return 1


class RetryDelay(int):
    pass


def next_delay(tables):
    stamp = reputation.now().timestamp()
    pending = (
        _get_connection()
        .execute("SELECT MIN(ready) FROM reminder_deletions")
        .fetchone()[0]
    )
    delay = min(20, max(0, pending - stamp)) if pending else 20
    for table in tables:
        row = next_row(_get_connection(), table, int(stamp + delay))
        if row:
            delay = min(delay, max(0, row["ready"] - stamp))
    return delay


_wakeup = asyncio.Event()


def wake():
    _wakeup.set()


async def run(bot):
    while True:
        try:
            delay = await dispatch(bot)
        except Exception as error:
            logging.error("Reminder scheduler: %s", type(error).__name__)
            delay = 20
        if isinstance(delay, RetryDelay):
            await asyncio.sleep(delay)
        else:
            _wakeup.clear()
            try:
                await asyncio.wait_for(_wakeup.wait(), delay)
            except TimeoutError:
                pass


def detail(item):
    return t.DETAIL.format(
        when(item["due"]),
        t.PERIODS[item["period"]],
        formatted(item["body"], item["entities"], True),
    )


def holiday_view(uid, draft, options):
    current = settings(uid)
    enabled = current["status"] != "off"
    options.update(enabled=enabled, lead=draft["lead"])
    status = t.HOLIDAY_ON if enabled else t.HOLIDAY_OFF
    if not enabled:
        return t.HOLIDAY.format(status, t.LEADS[draft["lead"]], draft["clock"])
    event = upcoming(uid, draft["lead"], draft["clock"], reputation.now())
    code, year, due = event
    text = t.NEXT.format(
        t.HOLIDAYS[code][2], holiday_date(code, year).strftime(t.DATE_FORMAT), when(due)
    )
    return t.HOLIDAY_NEXT.format(
        status, t.LEADS[draft["lead"]], draft["clock"], text
    )


def render(uid, draft, options):
    screen = draft["screen"]
    if screen == "home":
        saved = load_draft(uid)
        options["pending"] = bool(saved)
        draft["drop_key"] = saved["key"] if saved else None
    if screen in t.CALENDAR:
        parts = draft.get("parts", {})
        options.update(parts=parts, year_page=draft.get("year_page", 0))
        selected = [
            str(parts["day"]) if "day" in parts else "",
            (
                t.GENITIVE[parts["month"] - 1]
                if "day" in parts
                else t.MONTHS[parts["month"] - 1].lower()
            )
            if "month" in parts
            else "",
            str(parts.get("year", "")),
        ]
        hint = (
            t.CHOSEN.format(t.DATE_PART_SEPARATOR.join(filter(None, selected)))
            if parts
            else ""
        )
        edit = bool(draft.get("version"))
        template = t.DATE_EDIT if edit else t.DATE
        calendar = t.CALENDAR_EDIT if edit else t.CALENDAR
        text = template.format(calendar[screen], hint)
        if edit and draft.get("due"):
            text += t.OLD.format(when(draft["due"]))
        return text
    if screen in ("holiday_time", "summary_time", "time"):
        clock = draft.get("clock")
        if screen == "time":
            options["day"] = draft["day"]
            clock = display_clock(local(draft["due"])) if draft.get("due") else None
        options["clock"] = clock
        if screen == "time":
            date_text = draft["day"].strftime(t.DATE_FORMAT)
            summary = (
                t.DATE_TIME.format(date=date_text, clock=clock)
                if clock
                else date_text
            )
            template = t.TIME_EDIT if draft.get("version") else t.TIME
            return template.format(summary)
        custom = draft.get("custom_clock") and not clock_option(clock)
        if screen == "holiday_time":
            if custom:
                return t.HOLIDAY_TIME_CUSTOM.format(clock or "")
            return t.HOLIDAY_TIME
        from data.study_reminders import texts as study_texts

        if custom:
            return study_texts.SUMMARY_TIME_CUSTOM.format(clock or "")
        return study_texts.SUMMARY_TIME
    if screen == "home":
        items = personal(uid)
        if items:
            nearest = t.NEAREST.format(detail(dict(items[0])))
        else:
            nearest = t.EMPTY
        return t.HOME.format(nearest)
    if screen == "list":
        items = personal(uid)
        pages = max(1, (len(items) + PAGE_SIZE - 1) // PAGE_SIZE)
        page = draft["page"] = min(max(draft.get("page", 0), 0), pages - 1)
        subset = items[page * PAGE_SIZE : (page + 1) * PAGE_SIZE]
        draft["keys"] = [(r["id"], r["version"]) for r in subset]
        from services.keyboards.reminders import item_label

        labels = [item_label(local(item["due"]), item["body"]) for item in subset]
        options.update(items=labels, page=page, pages=pages)
        return (
            t.LIST.format(len(items), MAX_ACTIVE, page + 1, pages)
            if items
            else t.EMPTY_LIST
        )
    if screen == "auto":
        from data.study_reminders.texts import duration

        p = auto_settings(uid)
        options.update(enabled=p["enabled"], minutes=p["minutes"])
        return t.AUTO.format(t.AUTO_STATUS[p["enabled"]], duration(p["minutes"]))
    if screen == "holidays":
        return holiday_view(uid, draft, options)
    if screen == "text":
        prompt = (t.TEXT_EDIT if draft.get("version") else t.TEXT).format(MAX_TEXT)
        previous = (
            t.OLD.format(formatted(draft["body"], draft["entities"], True))
            if draft.get("body")
            else ""
        )
        return t.TEXT_SCREEN.format(prompt=prompt, previous=previous)
    if screen == "preview":
        options["editing"] = bool(draft["version"])
    if screen == "repeat":
        template = t.REPEAT_EDIT if draft.get("version") else t.REPEAT
        return template.format(when(draft["due"]))
    if screen not in ("card", "delete", "preview"):
        from services.study_reminders import view

        return view(uid, draft, options)
    template = {
        "card": t.CARD,
        "delete": t.DELETE,
        "preview": t.PREVIEW_EDIT if draft.get("version") else t.PREVIEW,
    }[screen]
    return template.format(detail(draft))


def error_text(error):
    return t.ERRORS[error].format(
        {
            "invalid": MAX_TEXT,
            "limit": MAX_ACTIVE,
            "date": reputation.now().strftime(t.DATE_FORMAT),
        }.get(error)
    )
