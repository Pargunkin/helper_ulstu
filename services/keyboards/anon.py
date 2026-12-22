from aiogram import types

from data.emoji import (
    ICON_BACK,
    ICON_DELETE,
    ICON_FAQ,
    ICON_READ,
)


def get_read_button():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Прочитано", 
                callback_data="anon_read",
                icon_custom_emoji_id=ICON_READ
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_end_dialog_button():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Закончить диалог", 
                callback_data="end_dialog",
                icon_custom_emoji_id=ICON_DELETE
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_anon_welcome_keyboard(faq_link: bool = False):
    if faq_link:
        kb = [
            [
                types.InlineKeyboardButton(
                    text="Назад в стесняшку",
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
    else:
        kb = [
            [
                types.InlineKeyboardButton(
                    text="Назад в меню",
                    callback_data="menu_main",
                    icon_custom_emoji_id=ICON_BACK
                )
            ]
        ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)
