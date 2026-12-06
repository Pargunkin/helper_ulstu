"""Клавиатуры раздела «Лидеры»."""

from aiogram import types

from data.emoji import ICON_BACK, ICON_LEADERS


def get_leaders_keyboard(page: int, total_pages: int):
    kb = []
    nav = []
    if page > 0:
        nav.append(
            types.InlineKeyboardButton(text="◀", callback_data=f"leaders_page_{page - 1}")
        )
    if page + 1 < total_pages:
        nav.append(
            types.InlineKeyboardButton(text="▶", callback_data=f"leaders_page_{page + 1}")
        )
    if nav:
        kb.append(nav)
    kb.append(
        [
            types.InlineKeyboardButton(
                text="Назад в меню",
                callback_data="menu_main",
                icon_custom_emoji_id=ICON_BACK,
            )
        ]
    )
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_consent_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Да, показывать",
                callback_data="leaders_consent_yes",
                icon_custom_emoji_id=ICON_LEADERS,
            ),
            types.InlineKeyboardButton(
                text="Нет, скрыть",
                callback_data="leaders_consent_no",
                icon_custom_emoji_id=ICON_BACK,
            ),
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)
