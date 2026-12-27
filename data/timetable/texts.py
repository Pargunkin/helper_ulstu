PAIRS_MENU = (
    "<tg-emoji emoji-id='5413879192267805083'>🗓</tg-emoji> <b>Расписание</b>\n\n"
    "Выберите, что вам нужно: найти <b>расписание конкретной группы</b>, <b>преподавателя</b> "
    "или <b>звонков</b>, нажав на кнопку из предложенных ниже..."
)
FAVORITE_ADDED = "Группа «{name}» успешно отмечена как избранная"
FAVORITE_REMOVED = "Группа «{name}» успешно удалена из избранных"
FAVORITE_PROMPT = (
    "<tg-emoji emoji-id='5337080053119336309'>👍</tg-emoji> <b>Избранная</b>\n\n"
    "Введите <b>название группы</b>, которую вы бы хотели сохранить как <b>избранную</b>... "
    "В дальнейшем в этом разделе будет показываться расписание <b>исключительно</b> выбранной группы!"
)
GROUPS_TITLE = "<tg-emoji emoji-id='5388670457249552219'>👥</tg-emoji> <b>Группы</b>"
TEACHERS_TITLE = "<tg-emoji emoji-id='5463335865235288297'>🤬</tg-emoji> <b>Преподавателя</b>"
GROUP_PROMPT = (
    "Введите <b>название группы</b>, расписание которой необходимо найти... "
    "В расписании — только группы ФИСТ."
)
GROUP_FAVORITE_HINT = (
    "<blockquote><tg-emoji emoji-id='5312026254751313956'>👍</tg-emoji> "
    "Если вы хотите видеть расписание <b>лишь одной группы</b>, отметьте её как <b>избранную</b>, "
    "нажав соответствующую кнопку ниже!</blockquote>"
)
TEACHER_PROMPT = (
    "Введите <b>имя</b>, <b>фамилию</b> или <b>отчество</b> преподавателя, "
    "расписание которого необходимо найти... В расписании — все факультеты."
)
RESULTS = "Страница <b>{page}</b> из <b>{pages}</b>"
SEARCH_TITLE = "<tg-emoji emoji-id='5379999674193172777'>🔭</tg-emoji> <b>Поиск: «{query}»</b>"
NO_MATCH = (
    "<tg-emoji emoji-id='5440660757194744323'>‼️</tg-emoji> По запросу «<b>{query}</b>» никого не нашёл!\n\n"
    "<i>Попробуйте только фамилию или проверьте написание...</i>"
)
GROUP_NO_MATCH = (
    "<tg-emoji emoji-id='5440660757194744323'>‼️</tg-emoji> По запросу «{query}» ничего не нашёл!\n\n"
    "<i>Попробуйте проверить написание...</i>"
)
UNAVAILABLE = (
    "<tg-emoji emoji-id='5447644880824181073'>⚠️</tg-emoji> "
    "Не удалось загрузить расписание. Попробуйте ещё раз позже..."
)
LOADING = (
    "<tg-emoji emoji-id='5447644880824181073'>⚠️</tg-emoji> "
    "Расписание загружается. Попробуйте открыть раздел чуть позже..."
)
EXPIRED = (
    "<tg-emoji emoji-id='5447644880824181073'>⚠️</tg-emoji> "
    "Этот список уже неактуален. Откройте поиск заново..."
)
NO_WEEK = "<tg-emoji emoji-id='5447644880824181073'>⚠️</tg-emoji> На эту дату расписание не опубликовано"
NO_LESSONS = "<tg-emoji emoji-id='5447644880824181073'>⚠️</tg-emoji> В расписании на этот день пар нет"
NEAREST = (
    "<tg-emoji emoji-id='5382357040008021292'>🆕</tg-emoji> "
    "Ближайшая пара: <b>{date} в {time}</b>"
)
STALE = "<i>Сохранённая копия от {date}. Данные могли измениться.</i>"
DATE_FORMAT = "%d.%m.%Y"
SHORT_DATE_FORMAT = "%d.%m"
TIME_FORMAT = "%H:%M"
FIELD_SEPARATOR = " • "
PEOPLE_SEPARATOR = ", "
LINE_SEPARATOR = "\n"
SECTION_SEPARATOR = "\n\n"
DAY_HEADER = "<blockquote><b>{name}</b>\n{weekday}, {date}</blockquote>"
SLOT = (
    "<b>{number}–{suffix} пара</b> "
    "<tg-emoji emoji-id='{emoji_id}'>🌿</tg-emoji> "
    "<b>{start}–{end}</b>"
)
PAIR_EMOJIS = (
    "5334604249286341738",
    "5337121138776504422",
    "5357198448732962689",
    "5337020563527331874",
    "5334812769948562803",
    "5353070379571114349",
    "5427187998837997131",
    "5334634271107741691",
)
WEEKDAYS = ("Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье")

GROUP_SEARCH = GROUPS_TITLE + "\n\n" + GROUP_PROMPT
GROUP_SEARCH_WITH_FAVORITE = GROUP_SEARCH + "\n\n" + GROUP_FAVORITE_HINT
TEACHER_SEARCH = TEACHERS_TITLE + "\n\n" + TEACHER_PROMPT
SEARCH_RESULTS = "{header}\n\n{prompt}\n\n{footer}"
TEACHER_LINK = "<a href='{url}'>{display}</a>"
SLOT_SUFFIX = ("ая", "ья")
