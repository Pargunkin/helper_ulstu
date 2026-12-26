from calendar import monthrange
from datetime import date
from services import reputation
from data.emoji import (
    ICON_CURRENT_FLOOR,
    ICON_DELETE,
    ICON_TODAY,
    ICON_PREV,
    ICON_NEXT,
    ICON_SCHEDULE,
)
from data.reminders.texts import MONTHS
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from data.emoji import ICON_BACK, ICON_REMINDERS, ICON_TOOLS
from data.reminders.texts import LEADS, PERIODS


def get_reminders_keyboard(
    screen,
    token,
    back=None,
    items=(),
    page=0,
    pages=1,
    enabled=False,
    lead=1,
    clock=None,
    year=None,
    month=None,
    year_page=0,
    has_text=False,
    pending=False,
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

    if pending:
        row(("Продолжить черновик", "resume"))
        row(("Удалить черновик", "drop", ICON_DELETE))
    if screen == "home":
        row(("Добавить", "add"), ("Мои напоминания", "list"))
        row(("Учебные напоминания", "study", ICON_SCHEDULE))
        row(("Праздники", "holidays"))
    elif screen == "list":
        for i, label in enumerate(items):
            row((label, f"item{i}"))
        arrows = []
        if page:
            arrows.append(("‹ Раньше", "prev"))
        if page + 1 < pages:
            arrows.append(("Позже ›", "next"))
        if arrows:
            row(*arrows)
        row(("Добавить", "add"))
    elif screen == "card":
        row(("Изменить текст", "edit_text"), ("Дата и время", "edit_date"))
        row(("Изменить повтор", "edit_repeat"), ("Удалить", "delete", ICON_DELETE))
    elif screen == "drop":
        row(("Да, удалить", "discard", ICON_DELETE), ("Отмена", "back"))
    elif screen == "delete":
        row(("Да, удалить", "confirm"), ("Отмена", "cancel"))
    elif screen == "holidays":
        for group in ((0, 1), (3, 7)):
            row(*[(LEADS[n], f"lead{n}", marker(lead == n)) for n in group])
        row(("Изменить время", "holiday_time"))
        if enabled:
            row(("Выключить", "disable"))
        else:
            row(("Включить", "enable"))
    elif study is not None:
        from services.keyboards.study_reminders import study_rows

        study_rows(screen, study, row, grid, marker)
    else:
        today = reputation.now().date()
        if screen == "text" and has_text:
            row(("Оставить текст", "keep"))
        if screen == "date":
            row(("Сегодня", "today", ICON_TODAY), ("Завтра", "tomorrow"))
            row(("Выбор года", "years"))
        elif screen == "year":
            first = today.year + year_page * 12
            grid([(str(n), f"y{n}") for n in range(first, min(9999, first + 12))], 3)
            arrows = []
            if year_page:
                arrows.append(("Раньше", "years_prev", ICON_PREV))
            if first + 12 < 9999:
                arrows.append(("Позже", "years_next", ICON_NEXT))
            if arrows:
                row(*arrows)
        elif screen == "month":
            grid(
                [
                    (name, f"m{n}")
                    for n, name in enumerate(MONTHS, 1)
                    if (year, n) >= (today.year, today.month)
                ],
                3,
            )
        elif screen == "day":
            grid(
                [
                    (str(n), f"d{n}")
                    for n in range(1, monthrange(year, month)[1] + 1)
                    if date(year, month, n) >= today
                ],
                7,
            )
        elif screen in ("time", "holiday_time", "summary_time"):
            hours = [f"{n:02}:00" for n in range(24)]
            grid(
                [
                    (label, f"hour{n}", marker(clock in (label, label + ":00")))
                    for n, label in enumerate(hours)
                ],
                4,
            )
            if clock and (
                clock[:5] not in hours or (len(clock) > 5 and clock[-2:] != "00")
            ):
                row((clock, "current", ICON_CURRENT_FLOOR))
        elif screen == "repeat":
            for n, label in PERIODS.items():
                row((label, f"period{n}"))
        elif screen == "preview":
            row(("Сохранить", "save"))
        row(("Отмена", "cancel"))

    tools = InlineKeyboardButton(
        text="Назад в инструменты",
        callback_data="menu_tools",
        icon_custom_emoji_id=ICON_TOOLS,
    )
    if back:
        from data.reminders.study import BACK_ICONS

        row(
            (
                back,
                "back",
                ICON_REMINDERS
                if back == "Назад в напоминалки"
                else BACK_ICONS.get(back),
            )
        )
        rows[-1].append(tools)
    else:
        rows.append([tools])
    if error:
        rows.append(
            [
                InlineKeyboardButton(
                    text="Назад в меню",
                    callback_data="menu_main",
                    icon_custom_emoji_id=ICON_BACK,
                )
            ]
        )
    return InlineKeyboardMarkup(inline_keyboard=rows)
