from data.emoji import ICON_SCHEDULE, ICON_GROUPS
from data.reminders.texts import CLOCK, ICON

TITLE = f"<tg-emoji emoji-id='{ICON_SCHEDULE}'>🗓</tg-emoji> <b>Учебные</b>"
GROUP = f"<tg-emoji emoji-id='{ICON_GROUPS}'>👥</tg-emoji> <b>Группа</b>"
HOME = TITLE + "\n\nВаша группа — <b>{}</b>.\n\nВыберите, о чём мне напоминать..."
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
PAIRS = "Напомню о занятии за <b>{}</b> до начала. Выберите другой вариант или введите количество минут от <b>1</b> до <b>1440</b>..."
SUMMARY = "В <b>{}</b> по Ульяновску пришлю расписание пар. В дни без пар расписание <b>{}</b>."
SUMMARY_TIME = ICON + "<b>Личное расписание</b>" + CLOCK
NO_DATA = "\n\n<i>Свежего расписания пока нет. Попробуйте позже...</i>"
DEMO_GROUP = "ПИбд-12"
DEMO_LESSON = (1, "Тестовый пример · Математика", "Иванов И И", "101", DEMO_GROUP)
DEMO_NOTICE = "Это тестовое уведомление. Настройки не изменены."
PAIR_TITLE = (
    f"<tg-emoji emoji-id='{ICON_SCHEDULE}'>🗓</tg-emoji> <b>Напоминание о парах</b>"
)
SCHEDULE_TITLE = f"<tg-emoji emoji-id='{ICON_SCHEDULE}'>🗓</tg-emoji> <b>Напоминание о расписании</b>\n<blockquote><b>{{}}</b>, {{}}</blockquote>"
NO_PAIRS = "Сегодня пар нет!"
INTERVALS = (5, 10, 15, 30, 60, 120, 180, 240, 300, 360)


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
    "group": "Не нашёл такую группу... Проверьте написание или попробуйте ещё раз после обновления расписания!",
    "minutes": "Введите <b>целое число минут</b> в указанном диапазоне...",
}
BACK = {
    "study": "Назад к учебным",
    "groups": "Назад к группе",
    "summary": "Назад к расписанию",
}
BACK_ICONS = {BACK["study"]: ICON_SCHEDULE, BACK["groups"]: ICON_GROUPS}
