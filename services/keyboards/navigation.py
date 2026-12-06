"""Клавиатуры карты кампуса."""

from aiogram import types

from data.emoji import (
    ICON_AUDITORIUM,
    ICON_BUILDING,
    ICON_CURRENT_FLOOR,
    ICON_GYM_NEW,
    ICON_GYM_OLD,
    ICON_MAP,
    ICON_NAV,
    ICON_LABS,
    ICON_SAUCER,
    ICON_SCHEDULE,
    ICON_SITE,
    ICON_TOOLS,
)


def get_map_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Аудитории 1–5",
                callback_data="map_auditoriums",
                icon_custom_emoji_id=ICON_AUDITORIUM
            )
        ],
        [
            types.InlineKeyboardButton(
                text="Корпус 3",
                callback_data="map_building_3",
                icon_custom_emoji_id=ICON_BUILDING
            ),
            types.InlineKeyboardButton(
                text="Корпус 5",
                callback_data="map_building_5",
                icon_custom_emoji_id=ICON_BUILDING
            ),
            types.InlineKeyboardButton(
                text="Корпус 6",
                callback_data="map_building_6",
                icon_custom_emoji_id=ICON_BUILDING
            )
        ],
        [
            types.InlineKeyboardButton(
                text="«Новый» спортзал",
                callback_data="map_place_sport_new",
                icon_custom_emoji_id=ICON_GYM_NEW
            ),
            types.InlineKeyboardButton(
                text="«Старый» спортзал",
                callback_data="map_place_sport_old",
                icon_custom_emoji_id=ICON_GYM_OLD
            )
        ],
        [
            types.InlineKeyboardButton(
                text="Фойе РЦНТК «Тарелка»",
                callback_data="map_place_tarelka",
                icon_custom_emoji_id=ICON_SAUCER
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


def get_floor_keyboard(
    building: str,
    floor: int,
    floors: int,
    per_row: int = 2,
    with_auditoriums: bool = False,
):
    """Клавиатура этажа: сразу все этажи, текущий отмечен галочкой."""
    kb = []
    if with_auditoriums:
        kb.append(
            [
                types.InlineKeyboardButton(
                    text="Аудитории 1–5",
                    callback_data="map_auditoriums",
                    icon_custom_emoji_id=ICON_AUDITORIUM
                )
            ]
        )

    buttons = [
        types.InlineKeyboardButton(
            text=f"{number} этаж",
            callback_data=f"map_floor_{building}_{number}",
            icon_custom_emoji_id=ICON_CURRENT_FLOOR if number == floor else None
        )
        for number in range(1, floors + 1)
    ]

    kb.extend(
        buttons[index:index + per_row]
        for index in range(0, len(buttons), per_row)
    )
    kb.append([
        types.InlineKeyboardButton(
            text="Назад в карту",
            callback_data="student_map",
            icon_custom_emoji_id=ICON_MAP
        ),
        types.InlineKeyboardButton(
            text="Назад в инструменты",
            callback_data="menu_tools",
            icon_custom_emoji_id=ICON_TOOLS
        )
    ])
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_auditoriums_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Корпус 3",
                callback_data="map_building_3",
                icon_custom_emoji_id=ICON_BUILDING
            ),
            types.InlineKeyboardButton(
                text="Корпус 6",
                callback_data="map_building_6",
                icon_custom_emoji_id=ICON_BUILDING
            )
        ],
        [
            types.InlineKeyboardButton(
                text="Назад в карту",
                callback_data="student_map",
                icon_custom_emoji_id=ICON_MAP
            ),
            types.InlineKeyboardButton(
                text="Назад в инструменты",
                callback_data="menu_tools",
                icon_custom_emoji_id=ICON_TOOLS
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_place_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Назад в карту",
                callback_data="student_map",
                icon_custom_emoji_id=ICON_MAP
            ),
            types.InlineKeyboardButton(
                text="Назад в инструменты",
                callback_data="menu_tools",
                icon_custom_emoji_id=ICON_TOOLS
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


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
