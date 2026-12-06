"""Карточки раздела «Сайт»."""

from aiogram import types

from data.emoji import (
    ICON_LABS,
    ICON_NAV,
    ICON_SCHEDULE,
    ICON_SITE,
    ICON_TOOLS,
)


def get_site_keyboard():
    """Карточка «Сайт»: две ветки и возвраты как у карты."""
    kb = [
        [
            types.InlineKeyboardButton(
                text="Где расписание?",
                callback_data="site_schedule",
                icon_custom_emoji_id=ICON_SCHEDULE
            ),
            types.InlineKeyboardButton(
                text="Где лабы?",
                callback_data="site_labs",
                icon_custom_emoji_id=ICON_LABS
            )
        ],
        [
            types.InlineKeyboardButton(
                text="Назад в навигацию",
                callback_data="menu_navigation",
                icon_custom_emoji_id=ICON_NAV
            ),
            types.InlineKeyboardButton(
                text="Назад в инструменты",
                callback_data="menu_tools",
                icon_custom_emoji_id=ICON_TOOLS
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)

def get_site_branch_keyboard():
    """Ветка внутри «Сайта»: назад в сайт и в навигацию."""
    kb = [
        [
            types.InlineKeyboardButton(
                text="Назад в сайт",
                callback_data="student_site",
                icon_custom_emoji_id=ICON_SITE
            ),
            types.InlineKeyboardButton(
                text="Назад в инструменты",
                callback_data="menu_tools",
                icon_custom_emoji_id=ICON_TOOLS
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)
