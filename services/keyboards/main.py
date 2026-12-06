"""Главное меню."""

from aiogram import types

from data.emoji import (
    ICON_LEADERS,
    ICON_STUDENT,
    ICON_TOOLS,
)


def get_main_menu():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Я — первокурсник",
                callback_data="menu_student",
                icon_custom_emoji_id=ICON_STUDENT
            )
        ],
        [
            types.InlineKeyboardButton(
                text="Инструменты",
                callback_data="menu_tools",
                icon_custom_emoji_id=ICON_TOOLS
            )
        ],
        [
            types.InlineKeyboardButton(
                text="Лидеры",
                callback_data="menu_leaders",
                icon_custom_emoji_id=ICON_LEADERS
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)
