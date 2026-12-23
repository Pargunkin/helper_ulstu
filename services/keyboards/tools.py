from aiogram import types

from data.emoji import (
    ICON_BACK,
    ICON_BELL,
    ICON_FACT,
    ICON_FAQ,
    ICON_NAV,
    ICON_PAIRS,
    ICON_QUOTE,
    ICON_REFRESH,
    ICON_SCHEDULE,
    ICON_SEARCH,
    ICON_TOOLS,
    ICON_WEATHER,
    ICON_WEATHER_NEAR,
)


def get_bell_keyboard(with_breaks: bool = False, from_pairs: bool = False):
    toggle_text = "Выключить перемены" if with_breaks else "Включить перемены"
    toggle_icon = "5411225014148014586" if with_breaks else "5416081784641168838"
    if from_pairs:
        back_text = "Назад в пары"
        back_callback = "schedule_pairs"
        back_icon = ICON_PAIRS
        toggle_callback = "pairs_bell_breaks_toggle"
        now_callback = "pairs_bell_now"
    else:
        back_text = "Назад в расписание"
        back_callback = "tool_schedule"
        back_icon = ICON_SCHEDULE
        toggle_callback = "bell_breaks_toggle"
        now_callback = "bell_now"

    kb = [
        [
            types.InlineKeyboardButton(
                text=toggle_text,
                callback_data=toggle_callback,
                icon_custom_emoji_id=toggle_icon
            ),
            types.InlineKeyboardButton(
                text="Сколько осталось?",
                callback_data=now_callback,
                icon_custom_emoji_id=ICON_BELL
            )
        ],
        [
            types.InlineKeyboardButton(
                text=back_text,
                callback_data=back_callback,
                icon_custom_emoji_id=back_icon
            ),
            types.InlineKeyboardButton(
                text="Назад в инструменты",
                callback_data="menu_tools",
                icon_custom_emoji_id=ICON_TOOLS
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_schedule_back_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Назад в расписание",
                callback_data="tool_schedule",
                icon_custom_emoji_id=ICON_SCHEDULE
            ),
            types.InlineKeyboardButton(
                text="Назад в инструменты",
                callback_data="menu_tools",
                icon_custom_emoji_id=ICON_TOOLS
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_bell_status_keyboard(from_pairs: bool = False):
    kb = [
        [
            types.InlineKeyboardButton(
                text="Обновить статус",
                callback_data="pairs_bell_now" if from_pairs else "bell_now",
                icon_custom_emoji_id=ICON_REFRESH
            )
        ],
        [
            types.InlineKeyboardButton(
                text="Назад в звонки",
                callback_data="pairs_bell" if from_pairs else "student_bell",
                icon_custom_emoji_id=ICON_BELL
            ),
            types.InlineKeyboardButton(
                text="Назад в инструменты",
                callback_data="menu_tools",
                icon_custom_emoji_id=ICON_TOOLS
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_bell_command_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Обновить статус",
                callback_data="bell_now_command",
                icon_custom_emoji_id=ICON_REFRESH
            )
        ],
        [
            types.InlineKeyboardButton(
                text="Назад в меню",
                callback_data="menu_main",
                icon_custom_emoji_id=ICON_BACK
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_weather_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Назад в инструменты",
                callback_data="menu_tools",
                icon_custom_emoji_id=ICON_TOOLS
            ),
            types.InlineKeyboardButton(
                text="Около УлГТУ",
                callback_data="tool_weather_near",
                icon_custom_emoji_id=ICON_WEATHER_NEAR
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_weather_result_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Назад в погоду",
                callback_data="tool_weather",
                icon_custom_emoji_id=ICON_WEATHER
            ),
            types.InlineKeyboardButton(
                text="Обновить статус",
                callback_data="tool_weather_near",
                icon_custom_emoji_id=ICON_REFRESH
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_weather_command_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Назад в меню",
                callback_data="menu_main",
                icon_custom_emoji_id=ICON_BACK
            ),
            types.InlineKeyboardButton(
                text="Обновить статус",
                callback_data="weather_now_command",
                icon_custom_emoji_id=ICON_REFRESH
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_tools_menu():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Навигация",
                callback_data="menu_navigation",
                icon_custom_emoji_id=ICON_NAV
            ),
            types.InlineKeyboardButton(
                text="Погода",
                callback_data="tool_weather",
                icon_custom_emoji_id=ICON_WEATHER
            )
        ],
        [
            types.InlineKeyboardButton(
                text="Расписание",
                callback_data="tool_schedule",
                icon_custom_emoji_id=ICON_SCHEDULE
            ),
            types.InlineKeyboardButton(
                text="Поиск преподавателя",
                callback_data="tool_teacher",
                icon_custom_emoji_id=ICON_SEARCH
            )
        ],
        [
            types.InlineKeyboardButton(
                text="Цитата дня",
                callback_data="tool_quote",
                icon_custom_emoji_id=ICON_QUOTE
            ),
            types.InlineKeyboardButton(
                text="Случайный факт",
                callback_data="tool_fact",
                icon_custom_emoji_id=ICON_FACT
            )
        ],
        [
            types.InlineKeyboardButton(
                text="Назад в меню",
                callback_data="menu_main",
                icon_custom_emoji_id=ICON_BACK
            ),
            types.InlineKeyboardButton(
                text="Стесняюсь спросить",
                callback_data="faq_ask_admin",
                icon_custom_emoji_id=ICON_FAQ
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_schedule_menu():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Пары",
                callback_data="schedule_pairs",
                icon_custom_emoji_id=ICON_PAIRS
            ),
            types.InlineKeyboardButton(
                text="Звонки",
                callback_data="student_bell",
                icon_custom_emoji_id=ICON_BELL
            )
        ],
        [
            types.InlineKeyboardButton(
                text="Назад в инструменты",
                callback_data="menu_tools",
                icon_custom_emoji_id=ICON_TOOLS
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_weather_error_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Назад в погоду",
                callback_data="tool_weather",
                icon_custom_emoji_id=ICON_WEATHER
            ),
            types.InlineKeyboardButton(
                text="Назад в меню",
                callback_data="menu_main",
                icon_custom_emoji_id=ICON_BACK
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_weather_error_command_keyboard():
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


def get_teacher_error_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Назад в инструменты",
                callback_data="menu_tools",
                icon_custom_emoji_id=ICON_TOOLS
            ),
            types.InlineKeyboardButton(
                text="Назад в меню",
                callback_data="menu_main",
                icon_custom_emoji_id=ICON_BACK
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)
