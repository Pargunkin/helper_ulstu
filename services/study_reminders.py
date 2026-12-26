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
    enabled=False,
    group="",
    pairs=False,
    summary=False,
    changes=False,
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
        before = settings(uid)
        prefs = before | updates
        reset = any(before[k] != prefs[k] for k in ("enabled", "changes", "group"))
        rebuild(db, uid, prefs, reset)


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
    previous = None
    for n, text in slots(rows):
        if s.timestamp(date.fromisoformat(day), PAIRS[n - 1][2]) <= due:
            continue
        if previous and n > previous + 1:
            lines.append(t.WINDOW.format(PAIRS[previous - 1][2], PAIRS[n - 1][1]))
        lines.append(text)
        previous = n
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


def differences(old, new, stamp):
    common = old.keys() & new.keys()

    def future(days):
        return {
            (day, *item)
            for day in common
            for item in days[day]
            if slot_start(day, item[0]) > stamp
        }

    left, right = future(old), future(new)
    added = sorted(right - left)
    for former in sorted(left - right):
        day, n, subject, teacher, room, group = former
        candidates = [r for r in added if r[2] == subject and r[5] == group]
        match = (
            min(
                candidates,
                key=lambda r: (r[:2] != former[:2], r[3] != teacher, r[4] != room, r),
            )
            if candidates
            else None
        )
        if match:
            added.remove(match)
            yield (t.CHANGED if match[:2] == (day, n) else t.MOVED), former, match
        else:
            yield t.REMOVED, former, None
    for item in added:
        yield t.ADDED, None, item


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


def rebuild(db, uid, prefs, reset=False):
    now = reputation.now()
    stamp = int(now.timestamp())
    today = now.date().isoformat()
    group = prefs["group"]
    schedule = groups().get(group) or {}
    row = db.execute(
        "SELECT baseline FROM study_settings WHERE user_id=?", (uid,)
    ).fetchone()
    old = json.loads(row[0]) if row and not reset else {}
    baseline = {k: v for k, v in old.items() if k >= today}
    enabled = prefs["enabled"]
    db.execute(
        "DELETE FROM study_deadlines WHERE user_id=? AND due<=?", (uid, stamp - 60)
    )
    if reset or not enabled or not prefs["changes"]:
        db.execute(
            "DELETE FROM study_events WHERE user_id=? AND kind='changes' AND status='active'",
            (uid,),
        )
        baseline = {}
    if (
        enabled
        and prefs["changes"]
        and schedule
        and not timetable.failed
        and timetable.snapshot.get("version") is not None
    ):
        new = {k: v for k, v in schedule.items() if k >= today and isinstance(v, list)}
        for label, before, after in differences(baseline, new, stamp):
            rows = [r for r in (before, after) if r]
            details = "\n→ ".join(
                date.fromisoformat(r[0]).strftime("%d.%m") + " • " + lesson(r[1:])
                for r in rows
            )
            key = json.dumps(
                ["change", group, timetable.snapshot.get("version"), before, after],
                ensure_ascii=False,
            )
            expires = min(slot_start(r[0], r[1]) for r in rows)
            enqueue(
                db,
                uid,
                key,
                "changes",
                t.ALERT.format(label, escape(group), details),
                stamp,
                expires,
            )
        baseline.update(new)
    wanted = set()

    def plan(key, kind, body, due, expires):
        wanted.add(key)
        enqueue(db, uid, key, kind, body, due, expires)

    if enabled and prefs["deadlines"]:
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
    if enabled:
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
        "SELECT id FROM study_events WHERE user_id=? AND status='active' AND kind!='changes'",
        (uid,),
    ).fetchall():
        if item[0] not in wanted:
            db.execute(
                "DELETE FROM study_events WHERE user_id=? AND id=?", (uid, item[0])
            )
    db.execute(
        """INSERT INTO study_settings VALUES(?,?,?,?) ON CONFLICT(user_id)
        DO UPDATE SET prefs=excluded.prefs,baseline=excluded.baseline,revision=excluded.revision""",
        (
            uid,
            json.dumps(prefs, ensure_ascii=False),
            json.dumps(baseline, ensure_ascii=False),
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
        status = texts.ON if p["enabled"] else texts.OFF
        lines = "\n".join(
            f"{name} • <b>{texts.ON if p[k] else texts.OFF}</b>"
            for k, name in t.KINDS.items()
        )
        text = t.HOME.format(
            status, escape(format_group_name(p["group"])) or t.NONE, lines
        )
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
            options["pending"] = bool(s.load_draft(uid))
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
            "pairs": t.PAIRS.format(p["lead"]),
            "summary": t.SUMMARY.format(
                p["clock"], "придёт" if p["empty"] else "не придёт"
            ),
            "changes": t.CHANGES,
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
        if screen != "deadlines" and not p["group"]:
            text += t.NO_GROUP
        if not p["enabled"]:
            text += t.OFF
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
