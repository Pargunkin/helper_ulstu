"""«О боте» и «Разработчики»."""

from aiogram import types

from data.emoji import (
    ICON_BACK,
    ICON_DEVELOPERS,
    ICON_FAQ,
)


def get_about_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Назад в меню",
                callback_data="menu_main",
                icon_custom_emoji_id=ICON_BACK
            ),
            types.InlineKeyboardButton(
                text="Разработчики",
                callback_data="about_developers",
                icon_custom_emoji_id=ICON_DEVELOPERS
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)

def get_developers_about_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Назад в описание",
                callback_data="tool_about",
                icon_custom_emoji_id="5422439311196834318"
            ),
            types.InlineKeyboardButton(
                text="Назад в меню",
                callback_data="menu_main",
                icon_custom_emoji_id=ICON_BACK
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)

def get_developers_anon_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Назад в аноним",
                callback_data="faq_ask_admin",
                icon_custom_emoji_id=ICON_FAQ
            ),
            types.InlineKeyboardButton(
                text="Назад в меню",
                callback_data="menu_main",
                icon_custom_emoji_id=ICON_BACK
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)
