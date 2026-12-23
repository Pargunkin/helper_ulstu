import difflib
import re
from datetime import date, datetime
from html import escape
from itertools import permutations

from data import timetable as texts
from data.bells.texts import PAIRS
from data.teachers.data import names_by_initials, normalize
from services.reputation import now
from services.timetable_client import monday, timetable


def search(kind: str, query: str) -> list[tuple[str, str]]:
    words = normalize(query).split()
    if query and (not words or len(query) > 100):
        return []
    if kind == "group":
        needle = "".join(words)
        matches = []
        for name in timetable.snapshot["groups"]:
            code = name.lower().replace("-", "")
            short = re.sub(r"[бм]д-", "", name).lower()
            if needle in code or needle in short:
                matches.append((name, name))
        return matches

    full = names_by_initials()
    scored = []
    for name in timetable.snapshot["teachers"]:
        label = full.get(normalize(name)) or name
        parts = normalize(label).split()
        if not words:
            score = 1
        elif len(words) <= min(len(parts), 4) and any(
            all(part.startswith(word) for part, word in zip(order, words))
            for order in permutations(parts, len(words))
        ):
            score = 3 if words[0] == parts[0] else 2
        elif len(words) == 1 and len(words[0]) >= 4:
            score = difflib.SequenceMatcher(None, words[0], parts[0]).ratio()
            if score < 0.78:
                continue
        else:
            continue
        scored.append((-score, label, name))
    return [(name, label) for _, label, name in sorted(scored)]


def search_text(kind: str, page: int, count: int) -> str:
    title, prompt = (texts.GROUPS, texts.GROUP_PROMPT) if kind == "group" else (
        texts.TEACHERS, texts.TEACHER_PROMPT,
    )
    pages = (count + texts.PAGE_SIZE - 1) // texts.PAGE_SIZE
    footer = texts.RESULTS.format(count=count, page=page + 1, pages=pages)
    return f"<b>{title}</b>\n\n{prompt}\n\n{footer}"


def day_text(label: str, kind: str, days: dict, day: date) -> str:
    lines = [texts.DAY_HEADER.format(name=escape(label), weekday=texts.WEEKDAYS[day.weekday()],
                                     date=day.strftime("%d.%m.%Y"))]
    if kind == "group" and (timetable.failed or timetable.snapshot["monday"] != monday(now().date()).isoformat()):
        updated = datetime.fromisoformat(timetable.snapshot["updated"])
        lines.append(texts.STALE.format(date=updated.strftime("%d.%m.%Y")))
    lessons = days.get(day.isoformat())
    if not lessons:
        lines.append(texts.NO_WEEK if lessons is None else texts.NO_LESSONS)
        nearest = next((d for d in sorted(days) if d > day.isoformat() and days[d]), None)
        if nearest:
            start = PAIRS[days[nearest][0][0] - 1][1]
            lines.append(texts.NEAREST.format(date=date.fromisoformat(nearest).strftime("%d.%m"), time=start))
    slots = {}
    for number, subject, teacher, room, group in lessons or ():
        key = (subject, room)
        people = slots.setdefault(number, {}).setdefault(key, [])
        person = teacher if kind == "group" else group
        if person and person not in people:
            people.append(person)
    for number, entries in slots.items():
        _, start, end = PAIRS[number - 1]
        section = [texts.SLOT.format(number=number, start=start, end=end)]
        for (subject, room), people in entries.items():
            section.append(escape(subject))
            section.append(" · ".join(escape(t) for t in (room, ", ".join(people)) if t))
        lines.append("\n".join(section))
    return "\n\n".join(lines)
