"""Тексты раздела «Лидеры»."""

LEADERS_HEADER = (
    "<tg-emoji emoji-id='5217822164362739968'>🏆</tg-emoji> <b>Лидеры</b>\n\n"
)

LEADERS_EMPTY = (
    LEADERS_HEADER
    + "Пока в топе никого нет. Очки дают за разделы, анонимные вопросы "
    "и серию дней подряд."
)

LEADERS_ROW = "{place}. {name} — <b>{points}</b> очков · серия {streak}"

LEADERS_SELF = (
    "\n<blockquote>Вы: <b>{place}</b> место · <b>{points}</b> очков · "
    "серия {streak}</blockquote>"
)

LEADERS_NO_PLACE = (
    "\n<blockquote>Вы пока без очков — откройте любой раздел бота.</blockquote>"
)

LEADERS_PAGE = "Страница {page} из {total}"

CONSENT_TEXT = (
    "<tg-emoji emoji-id='5217822164362739968'>🏆</tg-emoji> "
    "<b>Рейтинг первокурсников</b>\n\n"
    "Показывать ваш <b>@username</b> в топе? Если откажетесь, вы останетесь "
    "в рейтинге, но в списке будете скрыты."
)
