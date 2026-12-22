from aiogram import types

from data.emoji import (
    ICON_ANON,
    ICON_BACK_FAQ,
    ICON_BOOK,
    ICON_CHAT,
    ICON_DEVELOPERS,
    ICON_DORM,
    ICON_EXPELLED,
    ICON_HELP,
    ICON_PROGRAMMING,
    ICON_QUEEN,
    ICON_RESOURCES,
    ICON_STUDENT,
    ICON_STUDENT_CENTER,
    ICON_TOOLS,
    ICON_TRANSLATE,
    ICON_WIFI,
)


def get_faq_back_button():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Назад в FAQ", 
                callback_data="menu_faq",
                icon_custom_emoji_id=ICON_BACK_FAQ
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_faq_survive_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Назад в FAQ", 
                callback_data="menu_faq",
                icon_custom_emoji_id=ICON_BACK_FAQ
            ),
            types.InlineKeyboardButton(
                text="Как не отчислиться?", 
                callback_data="faq_expelled",
                icon_custom_emoji_id=ICON_EXPELLED
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_faq_expelled_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Академ. отпуск", 
                callback_data="faq_academic",
                icon_custom_emoji_id=ICON_QUEEN
            ),
            types.InlineKeyboardButton(
                text="Я тут выживу?", 
                callback_data="faq_survive",
                icon_custom_emoji_id=ICON_HELP
            )
        ],
        [
            types.InlineKeyboardButton(
                text="Назад в FAQ", 
                callback_data="menu_faq",
                icon_custom_emoji_id=ICON_BACK_FAQ
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_faq_slang_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Назад к первокурснику", 
                callback_data="menu_student",
                icon_custom_emoji_id=ICON_STUDENT
            ),
            types.InlineKeyboardButton(
                text="Программистский сленг", 
                callback_data="faq_prog_slang",
                icon_custom_emoji_id=ICON_PROGRAMMING
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_faq_prog_slang_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Назад в сленг", 
                callback_data="faq_slang",
                icon_custom_emoji_id=ICON_TRANSLATE
            ),
            types.InlineKeyboardButton(
                text="Назад к первокурснику", 
                callback_data="menu_student",
                icon_custom_emoji_id=ICON_STUDENT
            )
             
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_faq_friends_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Назад в FAQ", 
                callback_data="menu_faq",
                icon_custom_emoji_id=ICON_BACK_FAQ
            ),
            types.InlineKeyboardButton(
                text="Ресурсы", 
                callback_data="menu_resources", 
                icon_custom_emoji_id=ICON_RESOURCES
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_faq_ask_admin_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Анонимный режим",
                callback_data="anon_start",
                icon_custom_emoji_id=ICON_ANON
            )
        ],
        [
            types.InlineKeyboardButton(
                text="Назад в инструменты",
                callback_data="menu_tools",
                icon_custom_emoji_id=ICON_TOOLS
            ),
            types.InlineKeyboardButton(
                text="Разработчики",
                callback_data="faq_developers",
                icon_custom_emoji_id=ICON_DEVELOPERS
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_faq_transfer_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Назад к первокурснику",
                callback_data="menu_student",
                icon_custom_emoji_id=ICON_STUDENT
            ),
            types.InlineKeyboardButton(
                text="ЦОС и деканат",
                callback_data="student_center",
                icon_custom_emoji_id=ICON_STUDENT_CENTER
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_faq_academic_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text="ЦОС",
                callback_data="student_center",
                icon_custom_emoji_id=ICON_STUDENT_CENTER
            ),
            types.InlineKeyboardButton(
                text="Как не отчислиться?",
                callback_data="faq_expelled",
                icon_custom_emoji_id=ICON_EXPELLED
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


def get_faq_study_places_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Назад в FAQ", 
                callback_data="menu_faq",
                icon_custom_emoji_id=ICON_BACK_FAQ
            ),
            types.InlineKeyboardButton(
                text="Хочу Wi–Fi", 
                callback_data="faq_wifi",
                icon_custom_emoji_id=ICON_WIFI
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_faq_menu():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Что такое БРС?",
                callback_data="faq_brs",
                icon_custom_emoji_id=ICON_BOOK
            ),
            types.InlineKeyboardButton(
                text="Как не отчислиться?",
                callback_data="faq_expelled",
                icon_custom_emoji_id=ICON_EXPELLED
            )
        ],
        [
            types.InlineKeyboardButton(
                text="Я тут выживу?",
                callback_data="faq_survive",
                icon_custom_emoji_id=ICON_HELP
            ),
            types.InlineKeyboardButton(
                text="Где посидеть?",
                callback_data="faq_study_places",
                icon_custom_emoji_id=ICON_DORM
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
