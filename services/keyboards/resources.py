"""Ресурсы: меню и карточки."""

from aiogram import types

from data.emoji import (
    ICON_CHAT,
    ICON_RESOURCES,
    ICON_SOFT,
    ICON_STUDENT,
    ICON_STUDENT_CENTER,
)


def get_resources_menu():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Софт",
                callback_data="student_software",
                icon_custom_emoji_id=ICON_SOFT
            ),
            types.InlineKeyboardButton(
                text="ЦОС и деканат",
                callback_data="student_center",
                icon_custom_emoji_id=ICON_STUDENT_CENTER
            )
        ],
        [
            types.InlineKeyboardButton(
                text="Назад к первокурснику",
                callback_data="menu_student",
                icon_custom_emoji_id=ICON_STUDENT
            ),
            types.InlineKeyboardButton(
                text="Как найти друзей?",
                callback_data="faq_friends",
                icon_custom_emoji_id=ICON_CHAT
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)

def get_resources_item_keyboard():
    """Карточка ресурса: второй уровень вложенности."""
    kb = [
        [
            types.InlineKeyboardButton(
                text="Назад в ресурсы",
                callback_data="menu_resources",
                icon_custom_emoji_id=ICON_RESOURCES
            ),
            types.InlineKeyboardButton(
                text="Назад к первокурснику",
                callback_data="menu_student",
                icon_custom_emoji_id=ICON_STUDENT
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)
