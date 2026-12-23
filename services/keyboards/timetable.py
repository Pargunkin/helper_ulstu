from datetime import date, timedelta

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from data.emoji import ICON_NEXT, ICON_PAIRS, ICON_PREV, ICON_SEARCH, ICON_TOOLS
from data.timetable import GROUPS, PAGE_SIZE, SHORT_DAYS, TEACHERS
from services.keyboards.tools import get_schedule_back_keyboard
from services.reputation import now
from services.timetable_client import monday


class PairsAction(CallbackData, prefix="pairs"):
    action: str
    index: int = 0
    day: str = ""


def _button(text, action, index=0, day="", icon=None):
    data = PairsAction(action=action, index=index, day=day).pack()
    return InlineKeyboardButton(text=text, callback_data=data, icon_custom_emoji_id=icon)


def _tools():
    return InlineKeyboardButton(text="Назад в инструменты", callback_data="menu_tools",
                                icon_custom_emoji_id=ICON_TOOLS)


def get_pairs_menu():
    rows = [[_button(GROUPS, "group", icon=ICON_SEARCH)],
            [_button(TEACHERS, "teacher", icon=ICON_SEARCH)]]
    return InlineKeyboardMarkup(inline_keyboard=rows + get_schedule_back_keyboard().inline_keyboard)


def get_pairs_search(kind: str, matches: list, page: int):
    start = page * PAGE_SIZE
    width = 2 if kind == "group" else 1
    choices = [_button(label, "day", i, icon=ICON_PAIRS)
               for i, (_, label) in enumerate(matches[start:start + PAGE_SIZE], start)]
    rows = [choices[i:i + width] for i in range(0, len(choices), width)]
    nav = []
    if page:
        nav.append(_button("Назад", "page", page - 1, icon=ICON_PREV))
    if start + PAGE_SIZE < len(matches):
        nav.append(_button("Далее", "page", page + 1, icon=ICON_NEXT))
    if nav:
        rows.append(nav)
    rows.append([InlineKeyboardButton(text="Назад в пары", callback_data="schedule_pairs",
                                      icon_custom_emoji_id=ICON_PAIRS), _tools()])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def get_pairs_day(index: int, day: date, days: dict):
    today = now().date()
    start = monday(day)
    week = [start + timedelta(days=i) for i in range(7)]
    buttons = []
    for current in week:
        label = f"{SHORT_DAYS[current.weekday()]} {current:%d.%m}"
        if current == day:
            label = f"[{label}]"
        buttons.append(_button(label, "day", index, current.isoformat()))
    rows = [buttons[:3], buttons[3:]]
    weeks = sorted({monday(date.fromisoformat(k)) for k in days} | {monday(today)})
    nav = []
    if weeks[0] < start:
        previous = max(w for w in weeks if w < start)
        nav.append(_button(f"С {previous:%d.%m}", "day", index, previous.isoformat(), ICON_PREV))
    if day != today:
        nav.append(_button("Сегодня", "day", index, today.isoformat()))
    if weeks[-1] > start:
        following = min(w for w in weeks if w > start)
        nav.append(_button(f"С {following:%d.%m}", "day", index, following.isoformat(), ICON_NEXT))
    if nav:
        rows.append(nav)
    rows.append([_button("Назад в поиск", "page", index // PAGE_SIZE, icon=ICON_SEARCH), _tools()])
    return InlineKeyboardMarkup(inline_keyboard=rows)
