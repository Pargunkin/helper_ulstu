"""Меню и кнопки возврата."""

from aiogram import types

from data.emoji import (
    ICON_APP,
    ICON_ATM,
    ICON_BACK,
    ICON_BELL,
    ICON_BOOK,
    ICON_CHAT,
    ICON_DEVELOPERS,
    ICON_DOCS,
    ICON_DORM,
    ICON_MILITARY,
    ICON_EXPELLED,
    ICON_FAQ,
    ICON_FACT,
    ICON_HELP,
    ICON_LEADERS,
    ICON_MAP,
    ICON_NAV,
    ICON_PASS,
    ICON_PE_CERT,
    ICON_QUEEN,
    ICON_QUOTE,
    ICON_SCHOLARSHIP,
    ICON_RESOURCES,
    ICON_SEARCH,
    ICON_SITE,
    ICON_SOFT,
    ICON_SPORT,
    ICON_STUDENT,
    ICON_STUDENT_CARD,
    ICON_STUDENT_CENTER,
    ICON_TOOLS,
    ICON_TRANSFER,
    ICON_TRANSLATE,
    ICON_WEATHER,
    ICON_WIFI,
)


def get_main_menu():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Я — первокурсник",
                callback_data="menu_student",
                icon_custom_emoji_id=ICON_STUDENT
            )
        ],
        [
            types.InlineKeyboardButton(
                text="Инструменты",
                callback_data="menu_tools",
                icon_custom_emoji_id=ICON_TOOLS
            )
        ],
        [
            types.InlineKeyboardButton(
                text="Лидеры",
                callback_data="menu_leaders",
                icon_custom_emoji_id=ICON_LEADERS
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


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


def get_navigation_menu():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Карта",
                callback_data="student_map",
                icon_custom_emoji_id=ICON_MAP
            ),
            types.InlineKeyboardButton(
                text="Сайт",
                callback_data="student_site",
                icon_custom_emoji_id=ICON_SITE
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


def get_resources_menu():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Софт",
                callback_data="student_software",
                icon_custom_emoji_id=ICON_SOFT
            ),
            types.InlineKeyboardButton(
                text="ЦОС и деканат",
                callback_data="student_center",
                icon_custom_emoji_id=ICON_STUDENT_CENTER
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


def get_resources_item_keyboard():
    """Карточка ресурса: второй уровень вложенности."""
    kb = [
        [
            types.InlineKeyboardButton(
                text="Назад в ресурсы",
                callback_data="menu_resources",
                icon_custom_emoji_id=ICON_RESOURCES
            ),
            types.InlineKeyboardButton(
                text="Назад к первокурснику",
                callback_data="menu_student",
                icon_custom_emoji_id=ICON_STUDENT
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
                text="Звонки",
                callback_data="student_bell",
                icon_custom_emoji_id=ICON_BELL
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


def get_about_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Назад в меню",
                callback_data="menu_main",
                icon_custom_emoji_id=ICON_BACK
            ),
            types.InlineKeyboardButton(
                text="Разработчики",
                callback_data="about_developers",
                icon_custom_emoji_id=ICON_DEVELOPERS
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_developers_about_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Назад в описание",
                callback_data="tool_about",
                icon_custom_emoji_id="5422439311196834318"
            ),
            types.InlineKeyboardButton(
                text="Назад в меню",
                callback_data="menu_main",
                icon_custom_emoji_id=ICON_BACK
            )
        ]
    ]
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


def get_developers_anon_keyboard():
    kb = [
        [
            types.InlineKeyboardButton(
                text="Назад в аноним",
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
    return types.InlineKeyboardMarkup(inline_keyboard=kb)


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
