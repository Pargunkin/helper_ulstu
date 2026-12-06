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

LEADERS_SELF_HIDDEN = (
    "\n<blockquote>Вы: <b>{place}</b> место · <b>{points}</b> очков · "
    "серия {streak} · <i>без ссылки на профиль</i></blockquote>"
)

LEADERS_NO_PLACE = (
    "\n<blockquote>Вы пока без очков — откройте любой раздел бота.</blockquote>"
)

LEADERS_PAGE = "Страница {page} из {total}"

CONSENT_TEXT = (
    "<tg-emoji emoji-id='5217822164362739968'>🏆</tg-emoji> "
    "<b>Рейтинг первокурсников</b>\n\n"
    "Показывать ссылку на ваш профиль (<b>@username</b>) в топе? Если откажетесь, "
    "вы останетесь в рейтинге, но без ссылки на профиль."
)

LEADERS_RULES_TEXT = (
    "<tg-emoji emoji-id='5217822164362739968'>🏆</tg-emoji> "
    "<b>За что дают очки</b>\n\n"
    "<tg-emoji emoji-id='5429355780501488471'>▪️</tg-emoji> "
    "<b>Первый заход за день</b> — 5 очков\n"
    "<tg-emoji emoji-id='5429355780501488471'>▪️</tg-emoji> "
    "<b>Серия дней подряд</b> — бонус от 1 до 7 очков (пропустили день — серия сбрасывается)\n"
    "<tg-emoji emoji-id='5429355780501488471'>▪️</tg-emoji> "
    "<b>Новый раздел за день</b> — 1 очко, до 10 разделов\n"
    "<tg-emoji emoji-id='5429355780501488471'>▪️</tg-emoji> "
    "<b>Анонимный вопрос</b> — 3 очка (не чаще раза в час, до 3 в день)\n\n"
    "<blockquote>Повторные нажатия в тот же раздел, открытие рейтинга и "
    "<code>/start</code> очков не дают.</blockquote>"
)
