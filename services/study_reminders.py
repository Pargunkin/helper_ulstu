import asyncio
import json
import re
from datetime import date, timedelta
from html import escape, unescape
from data.timetable.texts import WEEKDAYS, PAIR_EMOJIS
from itertools import groupby

from data.bells.texts import PAIRS
from data.reminders import texts
from data.study_reminders import texts as t
from services import reminders as s, reputation
from services.timetable import (
    render_teacher,
    slot_header,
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


def slots(rows):
    for n, items in groupby(sorted(set(map(tuple, rows))), key=lambda r: r[0]):
        yield n, list(items)


def render_alert(kind, group, day, rows, simulated_start=None):
    title = (
        t.PAIR_TITLE
        if kind == "pairs"
        else t.SCHEDULE_TITLE.format(
            s.calendar_label(day), WEEKDAYS[day.weekday()].lower()
        )
    )
    blocks = []
    for n, items in slots(rows):
        header = slot_header(
            n, PAIR_EMOJIS[(n - 1) % len(PAIR_EMOJIS)], simulated_start
        )
        entries = []
        for _, subject, teacher, room, subgroup in items:
            label = escape(format_group_name(group))
            extra = escape(format_group_name(subgroup.strip()))
            if extra:
                label = (
                    extra
                    if label.casefold() in extra.casefold()
                    else t.GROUP_WITH_SUBGROUP.format(group=label, subgroup=extra)
                )
            fields = {
                "room": escape(format_room(room)),
                "teacher": render_teacher(
                    format_teacher_name(teacher), teacher, group, day
                ),
                "group": label,
            }
            details = t.DETAIL_SEPARATOR.join(
                template.format(value=fields[key])
                for key, template in t.DETAIL_FIELDS.items()
                if fields[key]
            )
            entries.append(
                t.ENTRY.format(subject=escape(format_subject(subject)), details=details)
            )
        blocks.append(
            t.LESSON.format(header=header, entries=t.ENTRY_SEPARATOR.join(entries))
        )
    body = t.ALERT.format(
        title=title, lessons=t.LESSON_SEPARATOR.join(blocks) or t.NO_PAIRS
    )
    if len(body.encode("utf-16-le")) > 8100:
        plain = unescape(re.sub(r"<[^>]+>", "", body)).encode("utf-16-le")
        if len(plain) > 8100:
            return (
                escape(plain[:8080].decode("utf-16-le", errors="ignore"))
                + texts.ELLIPSIS
            )
    return body


def queued_alert(row):
    if not row["body"].startswith("["):
        return row["body"]
    group, day, rows = json.loads(row["body"])
    return render_alert(row["kind"], group, date.fromisoformat(day), rows)


def preview_alert(kind):
    now = reputation.now()
    group = next(
        (
            name
            for name, _ in matches(t.DEMO_GROUP)
            if name.casefold() == t.DEMO_GROUP.casefold()
        ),
        t.DEMO_GROUP,
    )
    days = [
        (date.fromisoformat(key), rows)
        for key, rows in groups().get(group, {}).items()
        if rows
    ]
    day, rows = min(
        days,
        key=lambda x: (x[0] < now.date(), abs(x[0] - now.date())),
        default=(now.date(), [t.DEMO_LESSON]),
    )
    if kind == "pairs":
        start = now + timedelta(minutes=5)
        _, rows = next(slots(rows))
        return render_alert(kind, group, start.date(), rows, start)
    return render_alert(kind, group, day, rows)


def revision():
    snap = timetable.snapshot
    return json.dumps(
        [
            "linked_lessons",
            reputation.now().date().isoformat(),
            snap.get("version"),
            snap.get("monday"),
            snap.get("updated"),
            timetable.failed,
        ]
    )


def enqueue(db, uid, key, kind, body, due, expires):
    body = json.dumps(body, ensure_ascii=False)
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
    wanted = set()

    def plan(key, kind, body, due, expires):
        wanted.add(key)
        enqueue(db, uid, key, kind, body, due, expires)

    if group:
        for offset in range(3):
            day = now.date() + timedelta(days=offset)
            key = day.isoformat()
            rows = schedule.get(key)
            if not isinstance(rows, list):
                continue
            if prefs["pairs"]:
                for n, items in slots(rows):
                    start = slot_start(key, n)
                    if start > stamp:
                        plan(
                            f"pair:{group}:{key}:{n}",
                            "pairs",
                            (group, key, items),
                            start - prefs["lead"] * 60,
                            start,
                        )
            if prefs["summary"] and (rows or prefs["empty"]):
                due = s.timestamp(day, prefs["clock"])
                plan(
                    "summary:" + key,
                    "summary",
                    (group, key, rows),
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
        statuses = {
            key: t.STATUS_ICONS[bool(p[key])]
            + (t.PAIRS_STATUS if key == "pairs" else t.SUMMARY_STATUS).format(
                texts.ON if p[key] else texts.OFF
            )
            for key in ("pairs", "summary")
        }
        text = t.HOME.format(
            t.GROUP_LINE.format(escape(format_group_name(p["group"]))),
            statuses["pairs"],
            statuses["summary"],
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
    if screen == "results":
        entries = matches(draft["query"])
        pages = max(1, (len(entries) + 5) // 6)
        page = draft["study_page"] = max(0, min(pages - 1, draft.get("study_page", 0)))
        visible = entries[page * 6 : page * 6 + 6]
        draft["choices"] = [entry[0] for entry in visible]
        opts.update(items=[entry[1][:60] for entry in visible], page=page, pages=pages)
        return t.RESULTS.format(page + 1, pages)
    if screen in t.KINDS:
        content = {
            "pairs": t.PAIRS.format(t.duration(p["lead"], accusative=True)),
            "summary": t.SUMMARY.format(
                p["clock"], t.EMPTY_DAY_STATUS[bool(p["empty"])]
            ),
        }
        status = t.STATUS_ICONS[bool(p[screen])] + t.NOTICE_STATUS.format(
            texts.ON if p[screen] else texts.OFF
        )
        return t.SETTINGS.format(
            icon=t.SETTINGS_ICONS[screen],
            title=t.KINDS[screen],
            status=status,
            content=content[screen],
        )
    raise ValueError("Invalid study screen")
