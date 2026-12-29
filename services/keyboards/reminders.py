from services.reminders import possible
from services import reputation
from data.emoji import (
    ICON_BACK,
    ICON_CURRENT_FLOOR,
    ICON_DELETE,
    ICON_GROUPS,
    ICON_PREV,
    ICON_TODAY,
    ICON_TOOLS,
    ICON_REMINDERS,
    ICON_REMINDERS_ADD,
    ICON_REMINDERS_AUTO,
    ICON_REMINDERS_DATE,
    ICON_REMINDERS_DISABLE,
    ICON_REMINDERS_DRAFT,
    ICON_REMINDERS_EDIT_TEXT,
    ICON_REMINDERS_ENABLE,
    ICON_REMINDERS_HOLIDAYS,
    ICON_REMINDERS_KEEP,
    ICON_REMINDERS_LIST,
    ICON_REMINDERS_NEXT,
    ICON_REMINDERS_PAIRS,
    ICON_REMINDERS_REPEAT,
    ICON_REMINDERS_SAVE,
    ICON_REMINDERS_SCHEDULE,
    ICON_REMINDERS_STUDY,
    ICON_REMINDERS_TIME,
    ICON_REMINDERS_YEAR,
)
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

PERIODS = {0: "Один раз", 1: "Ежедневно", 7: "Еженедельно", 14: "Раз в две недели"}
LEADS = {0: "В день праздника", 1: "За 1 день", 3: "За 3 дня", 7: "За 7 дней"}
MONTHS = (
    "Январь",
    "Февраль",
    "Март",
    "Апрель",
    "Май",
    "Июнь",
    "Июль",
    "Август",
    "Сентябрь",
    "Октябрь",
    "Ноябрь",
    "Декабрь",
)
BACK = {
    "home": "Назад в напоминалки",
    "list": "Назад в список",
    "card": "Назад в карточку",
    "text": "Назад к тексту",
    "date": "Назад к дате",
    "year": "Назад к году",
    "month": "Назад к месяцу",
    "day": "Назад к числу",
    "time": "Назад ко времени",
    "repeat": "Назад к повтору",
    "holidays": "Назад в праздники",
    "study": "Назад к учебным",
    "groups": "Назад к группе",
    "summary": "Назад к расписанию",
}
RETRY = {
    "date": "Назад к дате",
    "year": "Назад к дате",
    "month": "Назад к дате",
    "day": "Назад к дате",
    "holiday_time": "Назад ко времени",
    "summary_time": "Назад ко времени",
    "auto": "Назад к автоудалению",
    "preview": "Назад к проверке",
    "pairs": "Назад к парам",
    "results": "Назад в поиск",
}
BACK_ICONS = {
    BACK["home"]: ICON_REMINDERS,
    BACK["list"]: ICON_REMINDERS_LIST,
    BACK["card"]: ICON_REMINDERS,
    BACK["text"]: ICON_REMINDERS_EDIT_TEXT,
    BACK["date"]: ICON_REMINDERS_DATE,
    BACK["year"]: ICON_REMINDERS_YEAR,
    BACK["month"]: ICON_REMINDERS_DATE,
    BACK["day"]: ICON_REMINDERS_DATE,
    BACK["time"]: ICON_REMINDERS_TIME,
    BACK["repeat"]: ICON_REMINDERS_REPEAT,
    BACK["holidays"]: ICON_REMINDERS_HOLIDAYS,
    BACK["study"]: ICON_REMINDERS_STUDY,
    BACK["groups"]: ICON_GROUPS,
    BACK["summary"]: ICON_REMINDERS_SCHEDULE,
    RETRY["auto"]: ICON_REMINDERS_AUTO,
    RETRY["preview"]: ICON_REMINDERS_SAVE,
    RETRY["pairs"]: ICON_REMINDERS_PAIRS,
    RETRY["results"]: ICON_GROUPS,
    "Назад": ICON_BACK,
}

AUTO_INTERVALS = {
    5: "5 минут",
    15: "15 минут",
    30: "30 минут",
    60: "1 час",
    120: "2 часа",
    360: "6 часов",
    720: "12 часов",
    1440: "24 часа",
}


def item_label(moment, body):
    label = " ".join(body.split())
    return (
        moment.strftime("%d.%m %H:%M · ")
        + label[:26]
        + ("…" if len(label) > 26 else "")
    )


def back_label(screen, history, error):
    if error:
        return RETRY.get(screen) or BACK.get(screen, "Назад")
    return BACK[history[-1]] if history else None


def get_reminders_keyboard(
    screen,
    token,
    back=None,
    items=(),
    page=0,
    pages=1,
    enabled=False,
    minutes=60,
    lead=1,
    clock=None,
    day=None,
    parts=None,
    year_page=0,
    has_text=False,
    pending=False,
    editing=False,
    study=None,
    error=False,
):
    rows = []

    def button(label, action, icon=None):
        return InlineKeyboardButton(
            text=label, callback_data=f"rem:{token}:{action}", icon_custom_emoji_id=icon
        )

    def row(*pairs):
        rows.append([button(*pair) for pair in pairs])

    def grid(pairs, width):
        for i in range(0, len(pairs), width):
            row(*pairs[i : i + width])

    def marker(selected):
        return ICON_CURRENT_FLOOR if selected else None

    if error:
        screen = "error"
    if screen == "home":
        if pending:
            row(
                ("Добавить", "add", ICON_REMINDERS_ADD),
                ("Черновик", "resume", ICON_REMINDERS_DRAFT),
            )
            row(("Удалить черновик", "drop", ICON_DELETE))
        else:
            row(("Добавить", "add", ICON_REMINDERS_ADD))
        row(
            ("Мои", "list", ICON_REMINDERS_LIST),
            ("Учебные", "study", ICON_REMINDERS_STUDY),
            ("Праздники", "holidays", ICON_REMINDERS_HOLIDAYS),
        )
    elif screen == "list":
        for i, label in enumerate(items):
            row((label, f"item{i}"))
        arrows = []
        if page:
            arrows.append(("Назад", "prev", ICON_PREV))
        if page + 1 < pages:
            arrows.append(("Далее", "next", ICON_REMINDERS_NEXT))
        if arrows:
            row(*arrows)
    elif screen == "card":
        row(
            ("Изменить текст", "edit_text", ICON_REMINDERS_EDIT_TEXT),
            ("Дата и время", "edit_date", ICON_REMINDERS_DATE),
        )
        row(
            ("Изменить повтор", "edit_repeat", ICON_REMINDERS_REPEAT),
            ("Удалить", "delete", ICON_DELETE),
        )
    elif screen == "delete":
        row(("Да, удалить", "confirm", ICON_DELETE))
    elif screen in ("holidays", "auto"):
        row(
            ("Выключить", "disable", ICON_REMINDERS_DISABLE)
            if enabled
            else ("Включить", "enable", ICON_REMINDERS_ENABLE)
        )
        if screen == "auto":
            grid(
                [
                    (label, f"auto{n}", marker(minutes == n))
                    for n, label in AUTO_INTERVALS.items()
                ],
                2,
            )
        else:
            for group in ((0, 1), (3, 7)):
                row(*[(LEADS[n], f"lead{n}", marker(lead == n)) for n in group])
            row(("Изменить время", "holiday_time", ICON_REMINDERS_TIME))
    elif study is not None and not error:
        from services.keyboards.study_reminders import study_rows

        study_rows(screen, study, row, grid, marker)
    else:
        now = reputation.now()
        today = now.date()
        parts = parts or {}
        if screen == "text" and has_text:
            row(("Оставить текст", "keep", ICON_REMINDERS_KEEP))
        if screen == "date":
            row(("Сегодня", "today", ICON_TODAY), ("Завтра", "tomorrow"))
            row(("Выбор года", "years", ICON_REMINDERS_YEAR))
        elif screen == "year":
            first = today.year + year_page * 12
            grid(
                [
                    (str(n), f"y{n}")
                    for n in range(first, min(9999, first + 12))
                    if possible(parts | {"year": n})
                ],
                3,
            )
            arrows = []
            if year_page:
                arrows.append(("Назад", "years_prev", ICON_PREV))
            if first + 12 < 9999:
                arrows.append(("Далее", "years_next", ICON_REMINDERS_NEXT))
            if arrows:
                row(*arrows)
        elif screen == "month":
            grid(
                [
                    (name, f"m{n}")
                    for n, name in enumerate(MONTHS, 1)
                    if possible(parts | {"month": n})
                ],
                3,
            )
        elif screen == "day":
            grid(
                [
                    (str(n), f"d{n}")
                    for n in range(1, 32)
                    if possible(parts | {"day": n})
                ],
                7,
            )
        elif screen in ("time", "holiday_time", "summary_time"):
            hours = [f"{n:02}:00" for n in range(24)]
            grid(
                [
                    (
                        label,
                        f"hour{n}",
                        marker(screen != "time" and clock in (label, label + ":00")),
                    )
                    for n, label in enumerate(hours)
                    if screen != "time"
                    or day is None
                    or day > today
                    or (day == today and n > now.hour)
                ],
                4,
            )
        elif screen == "repeat":
            for n, label in PERIODS.items():
                row((label, f"period{n}"))
        elif screen == "preview":
            if editing:
                row(
                    ("Сохранить", "save", ICON_REMINDERS_SAVE),
                    ("Назад к карточке", "leave_preview"),
                )
            else:
                row(("Сохранить", "save", ICON_REMINDERS_SAVE))

    tools = InlineKeyboardButton(
        text="Назад в инструменты",
        callback_data="menu_tools",
        icon_custom_emoji_id=ICON_TOOLS,
    )
    if screen != "home":
        label = back or BACK["home"]
        icon = BACK_ICONS.get(label)
        row((label, "retry" if error else "back", icon))
        rows[-1].append(tools)
    else:
        rows.append([tools, button("Автоудаление", "auto", ICON_REMINDERS_AUTO)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def get_notification_keyboard(token=None, *, demo=False):
    from services.keyboards.anon import get_read_button

    def button(text, data, icon=None):
        return InlineKeyboardButton(
            text=text, callback_data=data, icon_custom_emoji_id=icon
        )

    if demo or token:
        right = button(
            "Отключить",
            "rem:demo" if demo else f"rem:stop:{token}",
            ICON_REMINDERS_DISABLE,
        )
    else:
        right = button("К напоминалкам", "tool_reminders", ICON_REMINDERS)
    read = get_read_button().inline_keyboard[0][0]
    return InlineKeyboardMarkup(inline_keyboard=[[read, right]])
