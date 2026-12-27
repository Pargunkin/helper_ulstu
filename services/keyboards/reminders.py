from services.reminders import possible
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

from data.emoji import ICON_REMINDERS, ICON_TOOLS
from data.reminders.texts import BACK, RETRY
from data.reminders.study import BACK_ICONS
from data.reminders.texts import LEADS, PERIODS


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
            row(("Добавить", "add"), ("Черновик", "resume"))
            row(("Удалить черновик", "drop", ICON_DELETE))
        else:
            row(("Добавить", "add"))
        row(
            ("Мои", "list"),
            ("Учебные", "study", ICON_SCHEDULE),
            ("Праздники", "holidays"),
        )
    elif screen == "list":
        for i, label in enumerate(items):
            row((label, f"item{i}"))
        arrows = []
        if page:
            arrows.append(("Назад", "prev", ICON_PREV))
        if page + 1 < pages:
            arrows.append(("Далее", "next", ICON_NEXT))
        if arrows:
            row(*arrows)
    elif screen == "card":
        row(("Изменить текст", "edit_text"), ("Дата и время", "edit_date"))
        row(("Изменить повтор", "edit_repeat"), ("Удалить", "delete", ICON_DELETE))
    elif screen == "delete":
        row(("Да, удалить", "confirm", ICON_DELETE))
    elif screen in ("holidays", "auto"):
        row(("Выключить", "disable") if enabled else ("Включить", "enable"))
        if screen == "auto":
            from data.reminders.study import duration
            from data.reminders.texts import AUTO_INTERVALS

            grid(
                [
                    (duration(n), f"auto{n}", marker(minutes == n))
                    for n in AUTO_INTERVALS
                ],
                2,
            )
            if minutes not in AUTO_INTERVALS:
                row((duration(minutes), f"auto{minutes}", marker(True)))
        else:
            for group in ((0, 1), (3, 7)):
                row(*[(LEADS[n], f"lead{n}", marker(lead == n)) for n in group])
            row(("Изменить время", "holiday_time"))
    elif study is not None and not error:
        from services.keyboards.study_reminders import study_rows

        study_rows(screen, study, row, grid, marker)
    else:
        today = reputation.now().date()
        parts = parts or {}
        if screen == "text" and has_text:
            row(("Оставить текст", "keep"))
        if screen == "date":
            row(("Сегодня", "today", ICON_TODAY), ("Завтра", "tomorrow"))
            row(("Выбор года", "years"))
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
                arrows.append(("Далее", "years_next", ICON_NEXT))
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
                ],
                4,
            )
            if clock and (
                clock[:5] not in hours or (len(clock) > 5 and clock[-2:] != "00")
            ):
                row((clock, "current", marker(screen != "time")))
        elif screen == "repeat":
            for n, label in PERIODS.items():
                row((label, f"period{n}"))
        elif screen == "preview":
            leave = (
                ("Назад к карточке", "leave_preview")
                if editing
                else (BACK["home"], "leave_preview", ICON_REMINDERS)
            )
            row(("Сохранить", "save"), leave)

    tools = InlineKeyboardButton(
        text="Назад в инструменты",
        callback_data="menu_tools",
        icon_custom_emoji_id=ICON_TOOLS,
    )
    if screen != "home":
        label = back or BACK["home"]
        icon = ICON_REMINDERS if label == BACK["home"] else BACK_ICONS.get(label)
        if label == RETRY["auto"]:
            icon = ICON_DELETE
        row((label, "retry" if error else "back", icon))
        rows[-1].append(tools)
    else:
        rows.append([tools, button("Автоудаление", "auto", ICON_DELETE)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def get_notification_keyboard(token=None, *, demo=False):
    from services.keyboards.anon import get_read_button

    def button(text, data, icon=None):
        return InlineKeyboardButton(
            text=text, callback_data=data, icon_custom_emoji_id=icon
        )

    if demo or token:
        right = button("Отключить", "rem:demo" if demo else f"rem:stop:{token}")
    else:
        right = button("К напоминалкам", "tool_reminders", ICON_REMINDERS)
    read = get_read_button().inline_keyboard[0][0]
    return InlineKeyboardMarkup(inline_keyboard=[[read, right]])
