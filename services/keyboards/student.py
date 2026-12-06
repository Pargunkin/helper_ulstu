"""Раздел «Я — первокурсник»: меню, секции."""

from aiogram import types

from data.emoji import (
    ICON_BACK,
    ICON_DOCS,
    ICON_FAQ,
    ICON_PE_CERT,
    ICON_QUEEN,
    ICON_RESOURCES,
    ICON_SCHOLARSHIP,
    ICON_SPORT,
    ICON_STUDENT,
    ICON_TRANSFER,
    ICON_TRANSLATE,
    ICON_WIFI,
)


def get_student_menu():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Хочу Wi–Fi",
                callback_data="faq_wifi",
                icon_custom_emoji_id=ICON_WIFI
            ),
            types.InlineKeyboardButton(
                text="Ресурсы",
                callback_data="menu_resources",
                icon_custom_emoji_id=ICON_RESOURCES
            )
        ],
        [
            types.InlineKeyboardButton(
                text="Секции",
                callback_data="student_sport",
                icon_custom_emoji_id=ICON_SPORT
            ),
            types.InlineKeyboardButton(
                text="Сленг",
                callback_data="faq_slang",
                icon_custom_emoji_id=ICON_TRANSLATE
            )
        ],
        [
            types.InlineKeyboardButton(
                text="Академ. отпуск",
                callback_data="faq_academic",
                icon_custom_emoji_id=ICON_QUEEN
            ),
            types.InlineKeyboardButton(
                text="Смена направления",
                callback_data="faq_transfer",
                icon_custom_emoji_id=ICON_TRANSFER
            )
        ],
        [
            types.InlineKeyboardButton(
                text="Документы",
                callback_data="menu_docs",
                icon_custom_emoji_id=ICON_DOCS
            ),
            types.InlineKeyboardButton(
                text="Стипендия, матпомощь",
                callback_data="student_scholarship",
                icon_custom_emoji_id=ICON_SCHOLARSHIP
            )
        ],
        [
            types.InlineKeyboardButton(
                text="Назад в меню",
                callback_data="menu_main",
                icon_custom_emoji_id=ICON_BACK
            ),
            types.InlineKeyboardButton(
                text="FAQ",
                callback_data="menu_faq",
                icon_custom_emoji_id=ICON_FAQ
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)

def get_sport_keyboard():
    """Секции: возврат и ссылка на справку."""
    kb = [
        [
            types.InlineKeyboardButton(
                text="Назад к первокурснику",
                callback_data="menu_student",
                icon_custom_emoji_id=ICON_STUDENT
            ),
            types.InlineKeyboardButton(
                text="Справка для физры",
                callback_data="docs_sport",
                icon_custom_emoji_id=ICON_PE_CERT
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)
