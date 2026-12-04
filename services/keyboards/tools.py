"""Клавиатуры расписания звонков."""

from aiogram import types

from data.emoji import (
    ICON_BACK,
    ICON_BELL,
    ICON_REFRESH,
    ICON_TOOLS,
)


def get_bell_keyboard(with_breaks: bool = False):
    toggle_text = "Выключить перемены" if with_breaks else "Включить перемены"
    toggle_icon = "5411225014148014586" if with_breaks else "5416081784641168838"

    kb = [
        [
            types.InlineKeyboardButton(
                text=toggle_text,
                callback_data="bell_breaks_toggle",
                icon_custom_emoji_id=toggle_icon
            ),
            types.InlineKeyboardButton(
                text="Сколько осталось?",
                callback_data="bell_now",
                icon_custom_emoji_id=ICON_BELL
            )
        ],
        [
            types.InlineKeyboardButton(
                text="Назад в инструменты",
                callback_data="menu_tools",
                icon_custom_emoji_id=ICON_TOOLS
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_bell_status_keyboard():
    """Статус, открытый из раздела «Звонки»."""
    kb = [
        [
            types.InlineKeyboardButton(
                text="Обновить статус",
                callback_data="bell_now",
                icon_custom_emoji_id=ICON_REFRESH
            )
        ],
        [
            types.InlineKeyboardButton(
                text="Назад в расписание",
                callback_data="student_bell",
                icon_custom_emoji_id=ICON_BELL
            ),
            types.InlineKeyboardButton(
                text="Назад в инструменты",
                callback_data="menu_tools",
                icon_custom_emoji_id=ICON_TOOLS
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_bell_command_keyboard():
    """Статус по команде /bell: панель при обновлении не меняется."""
    kb = [
        [
            types.InlineKeyboardButton(
                text="Обновить статус",
                callback_data="bell_now_command",
                icon_custom_emoji_id=ICON_REFRESH
            )
        ],
        [
            types.InlineKeyboardButton(
                text="Назад в меню",
                callback_data="menu_main",
                icon_custom_emoji_id=ICON_BACK
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)
