from data.emoji import (
    ICON_GROUPS,
    ICON_REMINDERS_DISABLE,
    ICON_REMINDERS_ENABLE,
    ICON_REMINDERS_PAIRS,
    ICON_REMINDERS_SCHEDULE,
    ICON_REMINDERS_STUDY,
)
from data.reminders.texts import CLOCK_BODY

STUDY_ICON = f"<tg-emoji emoji-id='{ICON_REMINDERS_STUDY}'>🧶</tg-emoji> "
GROUP_ICON = f"<tg-emoji emoji-id='{ICON_GROUPS}'>👥</tg-emoji> "
PAIRS_ICON = f"<tg-emoji emoji-id='{ICON_REMINDERS_PAIRS}'>✨</tg-emoji> "
SCHEDULE_ICON = f"<tg-emoji emoji-id='{ICON_REMINDERS_SCHEDULE}'>🗓</tg-emoji> "
TITLE = STUDY_ICON + "<b>Учебные</b>"
GROUP = GROUP_ICON + "<b>Группа</b>"
GROUP_LINE = (
    "<tg-emoji emoji-id='5456140674028019486'>⚡️</tg-emoji> "
    + "Ваша группа — <b>{}</b>"
)
PAIRS_STATUS = "Уведомления о парах <b>{}</b>"
SUMMARY_STATUS = "Уведомления о расписании <b>{}</b>"
STATUS_ICONS = {
    True: f"<tg-emoji emoji-id='{ICON_REMINDERS_ENABLE}'>✅</tg-emoji> ",
    False: f"<tg-emoji emoji-id='{ICON_REMINDERS_DISABLE}'>❌</tg-emoji> ",
}
HOME = (
    TITLE
    + "\n\n{}\n{}\n{}\n\nВыберите, о чём мне напоминать..."
)
FIRST = (
    TITLE
    + "\n\nДля начала выберите <b>группу ФИСТ</b> или введите её название... Избранная группа в расписании останется прежней!"
)
GROUP_PROMPT = (
    GROUP
    + "\n\nВведите <b>название группы ФИСТ</b> или выберите избранную, если она есть... Избранная группа в расписании при этом не изменится!"
)
RESULTS = GROUP + "\n\nВыберите <b>свою группу</b>... Страница <b>{}</b> из <b>{}</b>"
KINDS = {
    "pairs": "О парах",
    "summary": "Личное расписание",
}
SETTINGS = "{icon}<b>{title}</b>\n\n{status}\n{content}"
SETTINGS_ICONS = {"pairs": PAIRS_ICON, "summary": SCHEDULE_ICON}
NOTICE_STATUS = "Уведомления <b>{}</b>"
EMPTY_DAY_STATUS = ("не придёт", "придёт")
PAIRS = "Напомню о занятии за <b>{}</b> до начала... Выберите <b>другой вариант</b> из предложенных кнопок ниже или введите своё количество минут от <b>1</b> до <b>1440</b>..."
SUMMARY = "<b>В {}</b> пришлю расписание пар... В дни без пар расписание <b>{}</b>. Вы можете менять <b>соответствующие настройки</b>, используя кнопки, которые можно увидеть ниже..."
SUMMARY_TIME = SCHEDULE_ICON + "<b>Личное расписание</b>" + CLOCK_BODY
SUMMARY_TIME_CUSTOM = (
    SUMMARY_TIME + "\n\n<blockquote>Отправлю в <b>{}</b></blockquote>"
)
NO_DATA = "\n\n<i>Свежего расписания пока нет. Попробуйте позже...</i>"
DEMO_GROUP = "ПИбд-12"
DEMO_LESSON = (1, "Тестовый пример · Математика", "Иванов И И", "101", DEMO_GROUP)
DEMO_NOTICE = "Это тестовое уведомление, никакие настройки не были изменены"
PAIR_TITLE = PAIRS_ICON + "<b>Напоминание о паре</b>"
SCHEDULE_TITLE = (
    SCHEDULE_ICON
    + "<b>Напоминание о расписании</b>\n<blockquote><b>{}</b>, {}</blockquote>"
)
ALERT = "{title}\n\n{lessons}"
LESSON_SEPARATOR = "\n\n"
LESSON = "{header}\n{entries}"
ENTRY_SEPARATOR = "\n"
ENTRY = "{subject}\n{details}"
DETAIL_FIELDS = {
    "room": "{value}",
    "teacher": "{value}",
    "group": "{value}",
}
DETAIL_SEPARATOR = " • "
GROUP_WITH_SUBGROUP = "{group} • {subgroup}"
NO_PAIRS = "Сегодня пар нет!"


def duration(minutes, accusative=False):
    def unit(n, forms):
        index = (
            2
            if 11 <= n % 100 <= 14
            else 0
            if n % 10 == 1
            else 1
            if 2 <= n % 10 <= 4
            else 2
        )
        return f"{n} {forms[index]}"

    hours, left = divmod(minutes, 60)
    return " ".join(
        filter(
            None,
            (
                unit(hours, ("час", "часа", "часов")) if hours else "",
                unit(left, ("минуту" if accusative else "минута", "минуты", "минут"))
                if left
                else "",
            ),
        )
    )


ERRORS = {
    "group": "<b>Не нашёл такую группу!</b> Проверьте написание или попробуйте ещё раз после обновления расписания...",
    "minutes": "Введите <b>целое число минут</b> в указанном диапазоне...",
}
