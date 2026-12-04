"""Клавиатуры инструкции по Wi-Fi."""

from aiogram import types

from data.emoji import (
    ICON_DORM,
    ICON_GUIDE,
    ICON_NEXT,
    ICON_PREV,
    ICON_STUDENT,
    ICON_WIFI,
)
from data.faq.wifi_guide import OS_ORDER, WIFI_OS


def get_faq_wifi_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Пошаговая инструкция",
                callback_data="wifi_guide",
                icon_custom_emoji_id=ICON_GUIDE
            )
        ],
        [
            types.InlineKeyboardButton(
                text="Назад к первокурснику",
                callback_data="menu_student",
                icon_custom_emoji_id=ICON_STUDENT
            ),
            types.InlineKeyboardButton(
                text="Где посидеть?",
                callback_data="faq_study_places",
                icon_custom_emoji_id=ICON_DORM
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_wifi_os_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text=WIFI_OS[key]["title"],
                callback_data=f"wifi_os_{key}",
                icon_custom_emoji_id=WIFI_OS[key]["emoji_id"]
            )
            for key in OS_ORDER
        ],
        [
            types.InlineKeyboardButton(
                text="Назад в Wi–Fi",
                callback_data="faq_wifi",
                icon_custom_emoji_id=ICON_WIFI
            ),
            types.InlineKeyboardButton(
                text="Назад к первокурснику",
                callback_data="menu_student",
                icon_custom_emoji_id=ICON_STUDENT
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_wifi_step_keyboard(os_key: str, index: int, total: int):
    """index — с нуля. На первом шаге нет «Назад», на последнем — «Далее»."""
    kb = []

    if index == 0:
        kb.append([
            types.InlineKeyboardButton(
                text="Далее",
                callback_data=f"wifi_step_{os_key}_{index + 2}",
                icon_custom_emoji_id=ICON_NEXT
            )
        ])
    elif index >= total - 1:
        kb.append([
            types.InlineKeyboardButton(
                text="Назад",
                callback_data=f"wifi_step_{os_key}_{index}",
                icon_custom_emoji_id=ICON_PREV
            )
        ])
    else:
        kb.append([
            types.InlineKeyboardButton(
                text="Назад",
                callback_data=f"wifi_step_{os_key}_{index}",
                icon_custom_emoji_id=ICON_PREV
            ),
            types.InlineKeyboardButton(
                text="Далее",
                callback_data=f"wifi_step_{os_key}_{index + 2}",
                icon_custom_emoji_id=ICON_NEXT
            )
        ])

    kb.append([
        types.InlineKeyboardButton(
            text="Назад в ОС",
            callback_data="wifi_guide",
            icon_custom_emoji_id=ICON_GUIDE
        ),
        types.InlineKeyboardButton(
            text="Назад к первокурснику",
            callback_data="menu_student",
            icon_custom_emoji_id=ICON_STUDENT
        )
    ])
    return types.InlineKeyboardMarkup(inline_keyboard=kb)
