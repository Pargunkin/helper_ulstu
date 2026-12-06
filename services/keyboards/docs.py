"""Документы: меню и карточки."""

from aiogram import types

from data.emoji import (
    ICON_APP,
    ICON_ATM,
    ICON_DOCS,
    ICON_MILITARY,
    ICON_PASS,
    ICON_PE_CERT,
    ICON_SPORT,
    ICON_STUDENT,
    ICON_STUDENT_CARD,
)


def get_docs_menu():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Воинский учёт",
                callback_data="docs_military",
                icon_custom_emoji_id=ICON_MILITARY
            ),
            types.InlineKeyboardButton(
                text="Справка для физры",
                callback_data="docs_sport",
                icon_custom_emoji_id=ICON_PE_CERT
            )
        ],
        [
            types.InlineKeyboardButton(
                text="Потеря пропуска",
                callback_data="docs_pass",
                icon_custom_emoji_id=ICON_PASS
            ),
            types.InlineKeyboardButton(
                text="Потеря студенческого",
                callback_data="docs_student_id",
                icon_custom_emoji_id=ICON_STUDENT_CARD
            )
        ],
        [
            types.InlineKeyboardButton(
                text="Назад к первокурснику",
                callback_data="menu_student",
                icon_custom_emoji_id=ICON_STUDENT
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)

def get_docs_item_keyboard():
    """Карточка документа: второй уровень вложенности."""
    kb = [
        [
            types.InlineKeyboardButton(
                text="Назад в документы",
                callback_data="menu_docs",
                icon_custom_emoji_id=ICON_DOCS
            ),
            types.InlineKeyboardButton(
                text="Назад к первокурснику",
                callback_data="menu_student",
                icon_custom_emoji_id=ICON_STUDENT
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)

def get_docs_sport_keyboard():
    """Справка для физры: ссылка на секции + два возврата."""
    kb = [
        [
            types.InlineKeyboardButton(
                text="Секции",
                callback_data="student_sport",
                icon_custom_emoji_id=ICON_SPORT
            )
        ],
        [
            types.InlineKeyboardButton(
                text="Назад в документы",
                callback_data="menu_docs",
                icon_custom_emoji_id=ICON_DOCS
            ),
            types.InlineKeyboardButton(
                text="Назад к первокурснику",
                callback_data="menu_student",
                icon_custom_emoji_id=ICON_STUDENT
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)

def get_docs_pass_keyboard():
    """Потеря пропуска: две ветки + возвраты."""
    kb = [
        [
            types.InlineKeyboardButton(
                text="Приложение",
                callback_data="docs_pass_app",
                icon_custom_emoji_id=ICON_APP
            ),
            types.InlineKeyboardButton(
                text="Банкомат",
                callback_data="docs_pass_atm",
                icon_custom_emoji_id=ICON_ATM
            )
        ],
        [
            types.InlineKeyboardButton(
                text="Назад в документы",
                callback_data="menu_docs",
                icon_custom_emoji_id=ICON_DOCS
            ),
            types.InlineKeyboardButton(
                text="Назад к первокурснику",
                callback_data="menu_student",
                icon_custom_emoji_id=ICON_STUDENT
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)

def get_docs_pass_branch_keyboard():
    """Ветка внутри «Потери пропуска»: назад в пропуск и к первокурснику."""
    kb = [
        [
            types.InlineKeyboardButton(
                text="Назад в потерю",
                callback_data="docs_pass",
                icon_custom_emoji_id=ICON_PASS
            ),
            types.InlineKeyboardButton(
                text="Назад к первокурснику",
                callback_data="menu_student",
                icon_custom_emoji_id=ICON_STUDENT
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)
