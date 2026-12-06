"""Общие кнопки возврата."""

from aiogram import types

from data.emoji import (
    ICON_BACK,
)


def get_back_menu():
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

def get_back_keyboard(label: str, callback_data: str, icon_custom_emoji_id: str = ICON_BACK):
    kb = [
        [
            types.InlineKeyboardButton(
                text=label,
                callback_data=callback_data,
                icon_custom_emoji_id=icon_custom_emoji_id
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)
