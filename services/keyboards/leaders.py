from aiogram import types

from data.emoji import (
    ICON_BACK,
    ICON_LEADERS_BACK,
    ICON_LEADERS_HIDE,
    ICON_LEADERS_RENAME,
    ICON_LEADERS_RULES,
    ICON_LEADERS_SHOW,
    ICON_NEXT,
    ICON_PREV,
    ICON_RESULT,
)


def get_leaders_keyboard(
    page: int,
    total_pages: int,
    can_rename: bool = False,
    can_hide: bool = False,
):
    kb = []
    nav = []
    if page > 0:
        nav.append(
            types.InlineKeyboardButton(
                text="Назад",
                callback_data=f"leaders_page_{page - 1}",
                icon_custom_emoji_id=ICON_PREV,
            )
        )
    if page + 1 < total_pages:
        nav.append(
            types.InlineKeyboardButton(
                text="Далее",
                callback_data=f"leaders_page_{page + 1}",
                icon_custom_emoji_id=ICON_NEXT,
            )
        )
    if nav:
        kb.append(nav)
    info_row = [
        types.InlineKeyboardButton(
            text="За что дают очки?",
            callback_data="leaders_rules",
            icon_custom_emoji_id=ICON_LEADERS_RULES,
        )
    ]
    if can_rename:
        info_row.append(
            types.InlineKeyboardButton(
                text="Изменить имя",
                callback_data="leaders_rename",
                icon_custom_emoji_id=ICON_LEADERS_RENAME,
            )
        )
    if can_hide:
        info_row.append(
            types.InlineKeyboardButton(
                text="Скрыть профиль",
                callback_data="leaders_hide",
                icon_custom_emoji_id=ICON_LEADERS_HIDE,
            )
        )
    kb.append(info_row)
    kb.append(
        [
            types.InlineKeyboardButton(
                text="Назад в меню",
                callback_data="menu_main",
                icon_custom_emoji_id=ICON_BACK,
            )
        ]
    )
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_consent_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Назад в меню",
                callback_data="menu_main",
                icon_custom_emoji_id=ICON_BACK,
            ),
            types.InlineKeyboardButton(
                text="Показывать никнейм",
                callback_data="leaders_consent_yes",
                icon_custom_emoji_id=ICON_LEADERS_SHOW,
            ),
        ],
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_rules_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Назад в лидеры",
                callback_data="menu_leaders",
                icon_custom_emoji_id=ICON_LEADERS_BACK,
            ),
            types.InlineKeyboardButton(
                text="Назад в меню",
                callback_data="menu_main",
                icon_custom_emoji_id=ICON_BACK,
            ),
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_rename_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Показывать никнейм",
                callback_data="leaders_consent_yes",
                icon_custom_emoji_id=ICON_LEADERS_SHOW,
            )
        ],
        [
            types.InlineKeyboardButton(
                text="Назад в лидеры",
                callback_data="leaders_board",
                icon_custom_emoji_id=ICON_LEADERS_BACK,
            ),
            types.InlineKeyboardButton(
                text="Назад в меню",
                callback_data="menu_main",
                icon_custom_emoji_id=ICON_BACK,
            ),
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_admin_result_keyboard(label: str = "Результат"):
    kb = [
        [
            types.InlineKeyboardButton(
                text="Назад в меню",
                callback_data="menu_main",
                icon_custom_emoji_id=ICON_BACK,
            ),
            types.InlineKeyboardButton(
                text=label,
                callback_data="leaders_result",
                icon_custom_emoji_id=ICON_RESULT,
            ),
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_nickname_error_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Назад в изменить",
                callback_data="leaders_rename",
                icon_custom_emoji_id=ICON_LEADERS_RENAME,
            ),
            types.InlineKeyboardButton(
                text="Назад в лидеры",
                callback_data="leaders_board",
                icon_custom_emoji_id=ICON_LEADERS_BACK,
            ),
        ],
        [
            types.InlineKeyboardButton(
                text="Назад в меню",
                callback_data="menu_main",
                icon_custom_emoji_id=ICON_BACK,
            ),
        ],
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)
