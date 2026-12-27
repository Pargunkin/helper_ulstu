import difflib
import hashlib
import random
import re
from datetime import date, datetime
from html import escape
from itertools import permutations

from data.timetable import PAGE_SIZE, TEACHER_PLACEHOLDERS, texts
from data.bells import texts as bells
from data.bells.texts import (
    PAIRS,
    favorite_note,
    group_no_week_text,
    status_text,
)
from data.teachers.data import names_by_initials, normalize
from services.reputation import now
from services.timetable_client import monday, timetable
from state import storage as app_state

BOT_START_URL = "https://t.me/helper_ulstu_bot?start="
LINK_TTL = 30 * 86400
_links_cleaned_day: str | None = None


def format_group_name(name: str) -> str:
    return name.replace("-", "–")


def format_room(name: str) -> str:
    return name.replace("-", "–")


def _link_key(token: str) -> int:
    return int(token, 16)


def _cleanup_links(cutoff: int) -> None:
    global _links_cleaned_day
    day = now().date().isoformat()
    if _links_cleaned_day == day:
        return
    _links_cleaned_day = day
    for key in app_state.timetable_links.keys():
        value = app_state.timetable_links.get(key)
        if not isinstance(value, dict) or int(value.get("created", 0)) < cutoff:
            app_state.timetable_links.pop(key, None)


def teacher_link(display: str, teacher: str, group: str, day: date) -> str:
    raw = f"{teacher}|{group}|{day.isoformat()}".encode("utf-8")
    token = hashlib.sha256(raw).hexdigest()[:12]
    timestamp = int(now().timestamp())
    _cleanup_links(timestamp - LINK_TTL)
    app_state.timetable_links[_link_key(token)] = {
        "teacher": teacher,
        "group": group,
        "day": day.isoformat(),
        "created": timestamp,
    }
    return texts.TEACHER_LINK.format(url=f"{BOT_START_URL}tr_{token}", display=escape(display))


def resolve_teacher_link(token: str) -> dict | None:
    if len(token) != 12 or any(c not in "0123456789abcdef" for c in token):
        return None
    value = app_state.timetable_links.get(_link_key(token))
    if not isinstance(value, dict):
        return None
    fields = ("teacher", "group", "day")
    if not all(isinstance(value.get(field), str) for field in fields):
        return None
    if int(value.get("created", 0)) < int(now().timestamp()) - LINK_TTL:
        return None
    return value


async def bell_status_text(chat_id: int) -> str:
    moment = now()
    day = moment.date()
    favorite = app_state.favorite_groups.get(chat_id)
    if not isinstance(favorite, str) or not favorite:
        return status_text(moment)
    label = format_group_name(favorite)
    note = favorite_note(label)
    if day.weekday() == 6:
        return bells.GROUP_STATUS.format(note=note, status=status_text(moment))
    days = timetable.snapshot.get("groups", {}).get(favorite)
    lessons = days.get(day.isoformat()) if isinstance(days, dict) else None
    if timetable.failed or not isinstance(lessons, list) or any(
        not isinstance(row, (list, tuple)) or len(row) != 5
        or not isinstance(row[0], int) or not 1 <= row[0] <= len(PAIRS)
        or not all(isinstance(field, str) for field in row[1:])
        for row in lessons
    ):
        return bells.GROUP_STATUS.format(note=note, status=group_no_week_text(label))
    pair_numbers = {entry[0] for entry in lessons}
    pair_details = group_pair_details(lessons, favorite, day)
    status = status_text(
        moment,
        pair_numbers=pair_numbers,
        group_name=label,
        pair_details=pair_details,
    )
    return bells.GROUP_STATUS.format(note=note, status=status)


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


def slot_header(number, emoji_id, simulated_start=None):
    _, start, end = PAIRS[number - 1]
    if simulated_start is not None:
        duration = datetime.strptime(end, "%H:%M") - datetime.strptime(start, "%H:%M")
        start = simulated_start.strftime(texts.TIME_FORMAT)
        end = (simulated_start + duration).strftime(texts.TIME_FORMAT)
    suffix = texts.SLOT_SUFFIX[number == 3]
    return texts.SLOT.format(number=number, suffix=suffix, start=start, end=end, emoji_id=emoji_id)


def render_teacher(
    display: str, raw_teacher: str, group_key: str, day: date
) -> str:
    if (
        raw_teacher
        and raw_teacher not in TEACHER_PLACEHOLDERS
    ):
        return teacher_link(display, raw_teacher, group_key, day)
    return escape(display)


def group_pair_details(
    lessons: list, group_key: str, day: date
) -> dict[int, str]:
    details: dict[int, list[str]] = {}
    seen: dict[int, set[tuple[str, str, str]]] = {}
    for number, subject, teacher, room, group in lessons or ():
        formatted_subject = format_subject(subject)
        raw_teacher = teacher or ""
        room_text = format_room((room or "").strip())
        teacher_html = (
            render_teacher(
                format_teacher_name(raw_teacher), raw_teacher, group_key, day
            )
            if raw_teacher
            else ""
        )
        key = (formatted_subject, raw_teacher, room_text)
        pair_seen = seen.setdefault(number, set())
        if key in pair_seen:
            continue
        pair_seen.add(key)
        if not formatted_subject and not room_text and not teacher_html:
            continue
        parts = []
        if formatted_subject:
            parts.append(bells.GROUP_SUBJECT.format(subject=escape(formatted_subject)))
        if room_text:
            parts.append(bells.GROUP_ROOM.format(room=escape(room_text)))
        if teacher_html:
            parts.append(bells.GROUP_TEACHER.format(teacher=teacher_html))
        if not parts:
            continue
        piece = bells.GROUP_FIELD_SEPARATOR.join(parts)
        details.setdefault(number, []).append(piece)
    return {number: bells.GROUP_LESSON_SEPARATOR.join(parts) for number, parts in details.items()}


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


def prompt_text(kind: str, other_groups: bool = False) -> str:
    if kind == "group":
        return texts.GROUP_SEARCH if other_groups else texts.GROUP_SEARCH_WITH_FAVORITE
    return texts.TEACHER_SEARCH


def results_text(kind: str, query: str, page: int, count: int) -> str:
    header = texts.SEARCH_TITLE.format(query=escape(query))
    prompt = texts.GROUP_PROMPT if kind == "group" else texts.TEACHER_PROMPT
    pages = (count + PAGE_SIZE - 1) // PAGE_SIZE
    footer = texts.RESULTS.format(page=page + 1, pages=pages)
    return texts.SEARCH_RESULTS.format(header=header, prompt=prompt, footer=footer)


def no_match_text(kind: str, query: str) -> str:
    template = texts.GROUP_NO_MATCH if kind == "group" else texts.NO_MATCH
    return template.format(query=escape(query))


def day_text(
    label: str,
    kind: str,
    days: dict,
    day: date,
    group_key: str | None = None,
) -> str:
    if kind == "group":
        label = format_group_name(label)
        group_key = group_key or label.replace("–", "-")
    lines = [texts.DAY_HEADER.format(name=escape(label), weekday=texts.WEEKDAYS[day.weekday()],
                                     date=day.strftime(texts.DATE_FORMAT))]
    if kind == "group" and (timetable.failed or timetable.snapshot["monday"] != monday(now().date()).isoformat()):
        updated = datetime.fromisoformat(timetable.snapshot["updated"])
        lines.append(texts.STALE.format(date=updated.strftime(texts.DATE_FORMAT)))
    lessons = days.get(day.isoformat())
    if not lessons:
        warning = texts.NO_WEEK if lessons is None else texts.NO_LESSONS
        nearest = next((d for d in sorted(days) if d > day.isoformat() and days[d]), None)
        if nearest:
            start = PAIRS[days[nearest][0][0] - 1][1]
            warning += texts.LINE_SEPARATOR + texts.NEAREST.format(date=date.fromisoformat(nearest).strftime(texts.SHORT_DATE_FORMAT), time=start)
        lines.append(warning)
    slots = {}
    for number, subject, teacher, room, group in lessons or ():
        room_text = format_room(room or "")
        key = (format_subject(subject), room_text)
        people = slots.setdefault(number, {}).setdefault(key, [])
        if kind == "group":
            display, raw_teacher = format_teacher_name(teacher), teacher
        else:
            display, raw_teacher = format_group_name(group), ""
        if display and all(existing[0] != display for existing in people):
            people.append((display, raw_teacher))
    emojis = random.sample(texts.PAIR_EMOJIS, len(slots))
    for (number, entries), emoji_id in zip(slots.items(), emojis):
        section = [slot_header(number, emoji_id)]
        for (subject, room), people in entries.items():
            section.append(escape(subject))
            rendered_people = []
            for display, raw_teacher in people:
                if kind == "group" and group_key and raw_teacher:
                    rendered_people.append(
                        render_teacher(display, raw_teacher, group_key, day)
                    )
                else:
                    rendered_people.append(escape(display))
            section.append(
                texts.FIELD_SEPARATOR.join(
                    part
                    for part in (
                        escape(room),
                        texts.PEOPLE_SEPARATOR.join(rendered_people),
                    )
                    if part
                )
            )
        lines.append(texts.LINE_SEPARATOR.join(section))
    return texts.SECTION_SEPARATOR.join(lines)
