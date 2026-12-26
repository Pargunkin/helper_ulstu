import asyncio
import json
import re
from datetime import date, timedelta
from html import escape, unescape
from itertools import groupby

from data.bells.texts import PAIRS
from data.reminders import study as t, texts
from services import reminders as s, reputation
from services.timetable import (
    format_subject,
    format_teacher_name,
    format_group_name,
    format_room,
    search,
)
from services.timetable_client import timetable
from state import storage

DEFAULTS = dict(
    group="",
    pairs=False,
    summary=False,
    deadlines=True,
    empty=False,
    lead=15,
    clock="07:30",
)
_last_sync = None


def settings(uid):
    row = (
        storage._get_connection()
        .execute("SELECT prefs FROM study_settings WHERE user_id=?", (uid,))
        .fetchone()
    )
    return DEFAULTS | (json.loads(row[0]) if row else {})


def groups():
    return timetable.snapshot.get("groups", {})


def matches(query):
    return search("group", query) if groups() else []


def deadlines(uid):
    return (
        storage._get_connection()
        .execute(
            "SELECT * FROM study_deadlines WHERE user_id=? AND due>? ORDER BY due,id LIMIT 50",
            (uid, int(reputation.now().timestamp())),
        )
        .fetchall()
    )


def task_text(item):
    return t.DETAIL.format(
        escape(" • ".join(filter(None, (item["title"], item["subject"])))),
        s.when(item["due"]),
        s.when(item["due"] - item["lead"] * 60),
    )


def save_task(uid, draft):
    with s.transaction() as db:
        if draft["due"] - draft["lead"] * 60 <= reputation.now().timestamp():
            return "early"
        if len(deadlines(uid)) >= 50:
            return "full"
        if not db.execute(
            "INSERT OR IGNORE INTO study_deadlines VALUES(?,?,?,?,?,?)",
            (
                uid,
                draft["key"],
                draft["title"],
                draft["subject"],
                draft["due"],
                draft["lead"],
            ),
        ).rowcount:
            return "stale"
        s.discard(db, uid, draft["key"])
        rebuild(db, uid, settings(uid))
        return "task"


def delete_task(uid, key):
    with s.transaction() as db:
        removed = db.execute(
            "DELETE FROM study_deadlines WHERE user_id=? AND id=?", (uid, key)
        )
        rebuild(db, uid, settings(uid))
        return "removed" if removed.rowcount else "stale"


def change(uid, **updates):
    with s.transaction() as db:
        prefs = settings(uid)
        for key, fields in (
            ("pairs", ("group", "pairs", "lead")),
            ("summary", ("group", "summary", "clock", "empty")),
        ):
            if any(k in updates and prefs[k] != updates[k] for k in fields):
                s.revoke(db, uid, key)
        rebuild(db, uid, prefs | updates)


def slot_start(day, n):
    return s.timestamp(date.fromisoformat(day), PAIRS[n - 1][1])


def lesson(item):
    n, subject, teacher, room, group = item
    _, start, end = PAIRS[n - 1]
    fields = (
        format_subject(subject),
        format_room(room),
        format_teacher_name(teacher),
        format_group_name(group),
    )
    return t.SLOT.format(
        n, start, end, " • ".join(escape(field) for field in fields if field)
    )


def slots(rows):
    for n, items in groupby(sorted(set(map(tuple, rows))), key=lambda r: r[0]):
        yield n, "\n".join(lesson(item) for item in items)


def summary(uid, day, rows, due):
    lines = []
    for n, text in slots(rows):
        if s.timestamp(date.fromisoformat(day), PAIRS[n - 1][2]) <= due:
            continue
        lines.append(text)
    if not lines:
        lines.append(t.FINISHED if rows else t.NO_PAIRS)
    tasks = [r for r in deadlines(uid) if s.local(r["due"]).date().isoformat() == day]
    if tasks:
        lines.append(t.TASKS)
        for task in tasks:
            lines.append(
                s.when(task["due"]).split()[-1]
                + " • "
                + escape(" • ".join(filter(None, (task["title"], task["subject"]))))
            )
    return "\n\n".join(lines)


def revision():
    snap = timetable.snapshot
    return json.dumps(
        [
            reputation.now().date().isoformat(),
            snap.get("version"),
            snap.get("monday"),
            snap.get("updated"),
            timetable.failed,
        ]
    )


def enqueue(db, uid, key, kind, body, due, expires):
    if len(body.encode("utf-16-le")) > 8100:
        plain = unescape(re.sub(r"<[^>]+>", "", body))
        body = (
            escape(
                plain.encode("utf-16-le")[:8080].decode("utf-16-le", errors="ignore")
            )
            + "…"
        )
    db.execute(
        """INSERT INTO study_events(user_id,id,kind,body,due,ready,expires) VALUES(?,?,?,?,?,?,?)
        ON CONFLICT(user_id,id) DO UPDATE SET body=excluded.body,due=excluded.due,
        ready=CASE WHEN study_events.due=excluded.due THEN study_events.ready ELSE excluded.ready END,
        expires=excluded.expires,version=study_events.version+1 WHERE study_events.status='active'""",
        (uid, key, kind, body, due, due, expires),
    )


def rebuild(db, uid, prefs):
    now = reputation.now()
    stamp = int(now.timestamp())
    group = prefs["group"]
    schedule = groups().get(group) or {}
    db.execute(
        "DELETE FROM study_deadlines WHERE user_id=? AND due<=?", (uid, stamp - 60)
    )
    wanted = set()

    def plan(key, kind, body, due, expires):
        wanted.add(key)
        enqueue(db, uid, key, kind, body, due, expires)

    if group and prefs["deadlines"]:
        for item in db.execute(
            "SELECT * FROM study_deadlines WHERE user_id=? AND (due>? OR (lead=0 AND due>?))",
            (uid, stamp, stamp - 60),
        ):
            due = item["due"] - item["lead"] * 60
            plan(
                "task:" + item["id"],
                "deadlines",
                texts.ICON
                + "<b>"
                + t.KINDS["deadlines"]
                + "</b>\n\n"
                + task_text(item),
                due,
                max(item["due"], due + 60),
            )
    if group:
        for offset in range(3):
            day = now.date() + timedelta(days=offset)
            key = day.isoformat()
            rows = schedule.get(key)
            if not isinstance(rows, list):
                continue
            heading = escape(format_group_name(group)) + " • " + day.strftime("%d.%m")
            if prefs["pairs"]:
                for n, text in slots(rows):
                    start = slot_start(key, n)
                    if start > stamp:
                        plan(
                            f"pair:{group}:{key}:{n}",
                            "pairs",
                            t.ALERT.format(t.KINDS["pairs"], heading, text),
                            start - prefs["lead"] * 60,
                            start,
                        )
            if prefs["summary"] and (rows or prefs["empty"]):
                due = s.timestamp(day, prefs["clock"])
                plan(
                    "summary:" + key,
                    "summary",
                    t.ALERT.format(
                        t.KINDS["summary"], heading, summary(uid, key, rows, due)
                    ),
                    due,
                    min(due + 3600, s.timestamp(day + timedelta(days=1), "00:00")),
                )
    for item in db.execute(
        "SELECT id FROM study_events WHERE user_id=? AND status='active'",
        (uid,),
    ).fetchall():
        if item[0] not in wanted:
            db.execute(
                "DELETE FROM study_events WHERE user_id=? AND id=?", (uid, item[0])
            )
    db.execute(
        """INSERT INTO study_settings(user_id,prefs,revision) VALUES(?,?,?) ON CONFLICT(user_id)
        DO UPDATE SET prefs=excluded.prefs,revision=excluded.revision""",
        (
            uid,
            json.dumps(prefs, ensure_ascii=False),
            revision(),
        ),
    )


async def refresh():
    global _last_sync
    db = storage._get_connection()
    marker = revision()
    if _last_sync == (db, marker):
        return
    with db:
        db.execute(
            "DELETE FROM study_events WHERE expires<?",
            (int(reputation.now().timestamp()) - s.DAY,),
        )
    last = 0
    while True:
        users = db.execute(
            "SELECT user_id FROM study_settings WHERE user_id>? AND revision!=? ORDER BY user_id LIMIT 20",
            (last, marker),
        ).fetchall()
        if not users:
            break
        for row in users:
            last = row[0]
            with s.transaction() as conn:
                rebuild(conn, last, settings(last))
        await asyncio.sleep(0)
        if marker != revision():
            return
    _last_sync = db, marker


def view(uid, draft, options):
    screen = draft["screen"]
    p = settings(uid)
    opts = options["study"] = {"prefs": p}
    if screen == "study":
        if not p["group"]:
            return t.FIRST
        text = t.HOME.format(escape(format_group_name(p["group"])))
        if (
            timetable.failed
            or not groups()
            or (p["group"] and p["group"] not in groups())
        ):
            text += t.NO_DATA
        return text
    if screen == "groups":
        fav = storage.favorite_groups.get(uid)
        if isinstance(fav, str) and fav in groups():
            draft["favorite"] = fav
            opts["favorite"] = format_group_name(fav)
        return t.GROUP_PROMPT
    if screen in ("results", "subject", "deadlines"):
        if screen == "results":
            entries = matches(draft["query"])
        elif screen == "subject":
            subjects = sorted(
                {
                    format_subject(item[1])
                    for day in groups().get(p["group"], {}).values()
                    for item in day
                    if item[1]
                }
            )
            entries = [(v, v) for v in subjects]
        else:
            entries = [
                (task["id"], s.when(task["due"]) + " • " + task["title"][:24])
                for task in deadlines(uid)
            ]
        pages = max(1, (len(entries) + 5) // 6)
        page = draft["study_page"] = max(0, min(pages - 1, draft.get("study_page", 0)))
        visible = entries[page * 6 : page * 6 + 6]
        draft["choices"] = [entry[0] for entry in visible]
        opts.update(items=[entry[1][:60] for entry in visible], page=page, pages=pages)
        if screen == "results":
            return t.RESULTS.format(page + 1, pages)
        if screen == "subject":
            return t.SUBJECT
    if screen in t.KINDS:
        content = {
            "pairs": t.PAIRS.format(t.duration(p["lead"], accusative=True)),
            "summary": t.SUMMARY.format(
                p["clock"], "придёт" if p["empty"] else "не придёт"
            ),
            "deadlines": t.DEADLINES,
        }
        text = (
            texts.ICON
            + "<b>"
            + t.KINDS[screen]
            + "</b> • "
            + (texts.ON if p[screen] else texts.OFF)
            + "\n\n"
            + content[screen]
        )
        return text
    if screen == "deadline_title":
        return t.DEADLINE_TITLE
    if screen == "deadline_lead":
        return t.LEAD
    if screen == "deadline_preview":
        return t.TITLE + "\n\n" + task_text(draft)
    if screen in ("task", "remove_task"):
        return (
            t.TITLE
            + "\n\n"
            + task_text(draft["task"])
            + ("\n\n" + t.DELETE if screen == "remove_task" else "")
        )
    raise ValueError("Invalid study screen")
