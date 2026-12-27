from datetime import date, timedelta

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from data.emoji import (
    ICON_BELL,
    ICON_DAY_SELECTED,
    ICON_FAVORITE,
    ICON_GROUPS,
    ICON_IDEAL_MATCH,
    ICON_NEXT,
    ICON_PREV,
    ICON_SCHEDULE,
    ICON_SEARCH,
    ICON_TEACHERS,
    ICON_TODAY,
    ICON_TOOLS,
    ICON_UNFAVORITE,
)
from data.timetable import PAGE_SIZE
from services.reputation import now
from services.timetable import is_exact_match
from services.timetable_client import monday


GROUPS = "Группы"
TEACHERS = "Преподавателя"
BELLS = "Звонки"
FAVORITE = "Избранная"
OTHER_GROUPS = "Другие группы"
UNFAVORITE = "Удалить избранную"
SHORT_DAYS = ("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс")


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


def _pairs(other_groups=False):
    if other_groups:
        return _button("Назад в избранную", "group")
    return InlineKeyboardButton(text="Назад в расписание", callback_data="tool_schedule",
                                icon_custom_emoji_id=ICON_SCHEDULE)


def get_pairs_menu():
    rows = [
        [
            _button(GROUPS, "group", icon=ICON_GROUPS),
            _button(TEACHERS, "teacher", icon=ICON_TEACHERS),
        ],
        [
            _tools(),
            InlineKeyboardButton(
                text=BELLS,
                callback_data="student_bell",
                icon_custom_emoji_id=ICON_BELL,
            ),
        ],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def get_pairs_search_back_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[[_pairs(), _tools()]])


def get_pairs_no_match_keyboard(kind: str):
    if kind == "group":
        back = _button("Назад в группы", "group", icon=ICON_GROUPS)
    else:
        back = _button("Назад к преподу", "teacher", icon=ICON_TEACHERS)
    return InlineKeyboardMarkup(inline_keyboard=[[back, _tools()]])


def get_pairs_group_keyboard(other_groups=False):
    if other_groups:
        return InlineKeyboardMarkup(inline_keyboard=[[_pairs(True), _tools()]])
    return InlineKeyboardMarkup(inline_keyboard=[
        [_button(FAVORITE, "favorite", icon=ICON_FAVORITE)],
        [_pairs(), _tools()],
    ])


def get_pairs_search(
    kind: str,
    matches: list,
    page: int,
    query: str = "",
    return_token: str | None = None,
    other_groups: bool = False,
):
    start = page * PAGE_SIZE
    width = 2 if kind == "group" else 1
    choices = []
    for i, (name, label) in enumerate(matches[start:start + PAGE_SIZE], start):
        icon = ICON_IDEAL_MATCH if i == 0 and is_exact_match(kind, query, name, label) else None
        choices.append(_button(label, "day", i, icon=icon))
    rows = [choices[i:i + width] for i in range(0, len(choices), width)]
    nav = []
    if page:
        nav.append(_button("Назад", "page", page - 1, icon=ICON_PREV))
    if start + PAGE_SIZE < len(matches):
        nav.append(_button("Далее", "page", page + 1, icon=ICON_NEXT))
    if nav:
        rows.append(nav)
    if kind == "teacher" and return_token:
        back = _button("Назад к группе", "return_group", day=return_token, icon=ICON_GROUPS)
    else:
        back = _pairs(other_groups)
    rows.append([back, _tools()])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def get_pairs_day(
    index: int,
    day: date,
    days: dict,
    favorite: bool = False,
    kind: str = "group",
    return_token: str | None = None,
    other_groups: bool = False,
):
    today = now().date()
    start = monday(day)
    week = [start + timedelta(days=i) for i in range(7)]
    buttons = []
    for current in week:
        label = f"{SHORT_DAYS[current.weekday()]} {current:%d.%m}"
        icon = ICON_DAY_SELECTED if current == day else None
        buttons.append(_button(label, "day", index, current.isoformat(), icon))
    rows = [buttons[:3], buttons[3:]]
    weeks = sorted({monday(date.fromisoformat(k)) for k in days} | {monday(today)})
    nav = []
    if weeks[0] < start:
        previous = max(w for w in weeks if w < start)
        nav.append(_button("Пред. неделя", "day", index, previous.isoformat(), ICON_PREV))
    if day != today:
        nav.append(_button("Сегодня", "day", index, today.isoformat(), ICON_TODAY))
    if weeks[-1] > start:
        following = min(w for w in weeks if w > start)
        nav.append(_button("След. неделя", "day", index, following.isoformat(), ICON_NEXT))
    if nav:
        rows.append(nav)
    if other_groups:
        back = _pairs(True)
    elif favorite:
        rows.append([
            _button(UNFAVORITE, "unfavorite", index, day.isoformat(), ICON_UNFAVORITE),
            _button(OTHER_GROUPS, "search_group", icon=ICON_GROUPS),
        ])
        back = _pairs()
    elif kind == "teacher" and return_token:
        back = _button("Назад к группе", "return_group", day=return_token, icon=ICON_GROUPS)
    else:
        action = "search_group" if kind == "group" else "search_teacher"
        back = _button("Назад в поиск", action, icon=ICON_SEARCH)
    rows.append([back, _tools()])
    return InlineKeyboardMarkup(inline_keyboard=rows)
