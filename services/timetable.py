import difflib
import random
import re
from datetime import date, datetime
from html import escape
from itertools import permutations

from data import timetable as texts
from data.bells.texts import PAIRS, group_no_week_text, status_text
from data.teachers.data import names_by_initials, normalize
from services.reputation import now
from services.timetable_client import monday, timetable
from state import storage as app_state


def format_group_name(name: str) -> str:
    return name.replace("-", "–")


async def bell_status_text(chat_id: int) -> str:
    favorite = app_state.favorite_groups.get(chat_id)
    if not isinstance(favorite, str) or not favorite:
        return status_text()
    days = await timetable.schedule(favorite)
    if days is None:
        return status_text()
    day = now().date()
    label = format_group_name(favorite)
    lessons = days.get(day.isoformat())
    if lessons is None:
        return group_no_week_text(label)
    pair_numbers = {entry[0] for entry in lessons}
    return status_text(pair_numbers=pair_numbers, group_name=label)


def format_teacher_name(name: str) -> str:
    parts = name.split()
    initials = 0
    while initials < len(parts) and initials < 2:
        token = parts[-1 - initials].rstrip(".")
        if len(token) == 1 and token.isalpha() and token.isupper():
            initials += 1
        else:
            break
    if not initials:
        return " ".join(parts)
    head = parts[:-initials]
    tail = [f"{part.rstrip('.')}." for part in parts[-initials:]]
    return " ".join(head + tail)


def format_subject(subject: str) -> str:
    return re.sub(r"\s*[–—-]\s*(?=\d+\s*п/г)", " — ", subject)


def search(kind: str, query: str) -> list[tuple[str, str]]:
    words = normalize(query).split()
    if not words or (query and len(query) > 100):
        return []
    if kind == "group":
        needle = "".join(words)
        matches = []
        for name in timetable.snapshot["groups"]:
            code = name.lower().replace("-", "")
            short = re.sub(r"[бм]д-", "", name).lower()
            if needle in code or needle in short:
                exact = needle == code or needle == short
                matches.append((0 if exact else 1, name))
        return [(name, format_group_name(name)) for _, name in sorted(matches)]

    full = names_by_initials()
    scored = []
    for name in timetable.snapshot["teachers"]:
        label = full.get(normalize(name)) or format_teacher_name(name)
        parts = normalize(label).split()
        if len(words) <= min(len(parts), 4) and any(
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


def is_exact_match(kind: str, query: str, name: str, label: str) -> bool:
    words = normalize(query).split()
    if not words:
        return False
    if kind == "group":
        needle = "".join(words)
        code = name.lower().replace("-", "")
        short = re.sub(r"[бм]д-", "", name).lower()
        return needle == code or needle == short
    label_words = normalize(label).split()
    name_words = normalize(name).split()
    if words == label_words:
        return True
    if len(words) <= len(label_words) and words == label_words[:len(words)]:
        return True
    return len(words) <= len(name_words) and words == name_words[:len(words)]


def prompt_text(kind: str) -> str:
    if kind == "group":
        return f"{texts.GROUPS_TITLE}\n\n{texts.GROUP_PROMPT}\n\n{texts.GROUP_FAVORITE_HINT}"
    return f"{texts.TEACHERS_TITLE}\n\n{texts.TEACHER_PROMPT}"


def results_text(kind: str, query: str, page: int, count: int) -> str:
    header = texts.SEARCH_TITLE.format(query=escape(query))
    prompt = texts.GROUP_PROMPT if kind == "group" else texts.TEACHER_PROMPT
    pages = (count + texts.PAGE_SIZE - 1) // texts.PAGE_SIZE
    footer = texts.RESULTS.format(page=page + 1, pages=pages)
    return f"{header}\n\n{prompt}\n\n{footer}"


def no_match_text(kind: str, query: str) -> str:
    template = texts.GROUP_NO_MATCH if kind == "group" else texts.NO_MATCH
    return template.format(query=escape(query))


def day_text(label: str, kind: str, days: dict, day: date) -> str:
    if kind == "group":
        label = format_group_name(label)
    lines = [texts.DAY_HEADER.format(name=escape(label), weekday=texts.WEEKDAYS[day.weekday()],
                                     date=day.strftime("%d.%m.%Y"))]
    if kind == "group" and (timetable.failed or timetable.snapshot["monday"] != monday(now().date()).isoformat()):
        updated = datetime.fromisoformat(timetable.snapshot["updated"])
        lines.append(texts.STALE.format(date=updated.strftime("%d.%m.%Y")))
    lessons = days.get(day.isoformat())
    if not lessons:
        warning = texts.NO_WEEK if lessons is None else texts.NO_LESSONS
        nearest = next((d for d in sorted(days) if d > day.isoformat() and days[d]), None)
        if nearest:
            start = PAIRS[days[nearest][0][0] - 1][1]
            warning += "\n" + texts.NEAREST.format(date=date.fromisoformat(nearest).strftime("%d.%m"), time=start)
        lines.append(warning)
    slots = {}
    for number, subject, teacher, room, group in lessons or ():
        key = (format_subject(subject), room)
        people = slots.setdefault(number, {}).setdefault(key, [])
        person = format_teacher_name(teacher) if kind == "group" else format_group_name(group)
        if person and person not in people:
            people.append(person)
    emojis = random.sample(texts.PAIR_EMOJIS, len(slots))
    for (number, entries), emoji_id in zip(slots.items(), emojis):
        _, start, end = PAIRS[number - 1]
        suffix = "ья" if number == 3 else "ая"
        section = [texts.SLOT.format(number=number, suffix=suffix, start=start, end=end, emoji_id=emoji_id)]
        for (subject, room), people in entries.items():
            section.append(escape(subject))
            section.append(" • ".join(escape(t) for t in (room, ", ".join(people)) if t))
        lines.append("\n".join(section))
    return "\n\n".join(lines)
