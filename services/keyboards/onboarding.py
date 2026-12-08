from aiogram import types

from data.emoji import ICON_ONBOARDING_DONE


def get_onboarding_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Прочитано",
                callback_data="onboarding_done",
                icon_custom_emoji_id=ICON_ONBOARDING_DONE,
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)
