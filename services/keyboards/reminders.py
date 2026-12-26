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
    period=0,
    error=False,
):
    rows = []

    def button(label, action, icon=None):
        return InlineKeyboardButton(
            text=label, callback_data=f"rem:{token}:{action}", icon_custom_emoji_id=icon
        )

    def row(*pairs):
        rows.append([button(*pair) for pair in pairs])

    if screen == "home":
        row(("Добавить", "add"), ("Мои напоминания", "list"))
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
        row(("Изменить повтор", "edit_repeat"), ("Удалить", "delete"))
    elif screen == "delete":
        row(("Да, удалить", "confirm"), ("Отмена", "cancel"))
    elif screen == "holidays":
        for group in ((0, 1), (3, 7)):
            row(*[(("✓ " if lead == n else "") + LEADS[n], f"lead{n}") for n in group])
        row(("Изменить время", "holiday_time"))
        if enabled:
            row(("Сохранить", "enable"), ("Выключить", "disable"))
        else:
            row(("Включить", "enable"))
    else:
        if screen == "date":
            row(("Сегодня", "today"), ("Завтра", "tomorrow"))
        elif screen in ("time", "holiday_time"):
            row(*[(f"{n:02}:00", f"hour{n}") for n in (9, 12, 18)])
        elif screen == "repeat":
            for n, label in PERIODS.items():
                row((("✓ " if n == period else "") + label, f"period{n}"))
        elif screen == "preview":
            row(("Сохранить", "save"))
        row(("Отмена", "cancel"))

    tools = InlineKeyboardButton(
        text="Назад в инструменты",
        callback_data="menu_tools",
        icon_custom_emoji_id=ICON_TOOLS,
    )
    if back:
        row((back, "back", ICON_REMINDERS if back == "Назад в напоминалки" else None))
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
