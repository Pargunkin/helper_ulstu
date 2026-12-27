import random
from datetime import datetime, time
from html import escape

from services.reputation import now as samara_now, today as samara_today


def samara_today_date():
    return datetime.fromisoformat(samara_today())

PAIRS: tuple[tuple[int, str, str], ...] = (
    (1, "08:30", "09:50"),
    (2, "10:00", "11:20"),
    (3, "11:30", "12:50"),
    (4, "13:30", "14:50"),
    (5, "15:00", "16:20"),
    (6, "16:30", "17:50"),
    (7, "18:00", "19:20"),
    (8, "19:30", "20:50"),
)

NIGHT_START = time(0, 0)
NIGHT_END = time(6, 0)

HOLIDAYS = {
    (9, 1): (
        "<tg-emoji emoji-id='5253944419870062295'>🎒</tg-emoji> <b>1 сентября</b>\n\n"
        "Пар ещё нет, зато есть стойкое ощущение, что лето закончилось подозрительно быстро. Поздравляем — вы снова студенты!"
    ),
    (1, 25): (
        "<tg-emoji emoji-id='5940598961948595734'>🎓</tg-emoji> <b>Татьянин день</b>\n\n"
        "День российского студенчества. Сегодня положено учиться только "
        "на отлично... или не учиться вовсе."
    ),
}

JOKE_NIGHT = (
    "<tg-emoji emoji-id='5208554136039073738'>🌙</tg-emoji> <b>Ночь</b>\n\n"
    "Пары спят, и вы идите. Даже конспекты не горят желанием вас видеть."
)
JOKE_SUMMER = (
    "<tg-emoji emoji-id='5402477260982731644'><tg-emoji emoji-id='5402477260982731644'>☀</tg-emoji>️</tg-emoji> <b>Лето</b>\n\n"
    "Учебный корпус скучает, но не настолько, чтобы вы туда шли."
)
JOKE_WEEKEND = (
    "<tg-emoji emoji-id='5195100606250889609'>🎉</tg-emoji> <b>Выходной</b>\n\n"
    "Официально можно ничего не делать. Используйте это по назначению."
)
JOKE_BEFORE = (
    "<tg-emoji emoji-id='5395463497783983254'>☕</tg-emoji> <b>Пары ещё не начались</b>\n\n"
    "Есть время выпить кофе и сделать вид, что выспался."
)
JOKE_AFTER = (
    "<tg-emoji emoji-id='5258409420626345095'>🏁</tg-emoji> <b>Пары закончились</b>\n\n"
    "Свобода наступила раньше, чем вы успели дойти до дома."
)
GROUP_STATUS = "{note}\n\n{status}"
GROUP_SUBJECT = "«<b>{subject}</b>»"
GROUP_ROOM = "в <b>{room}</b>"
GROUP_TEACHER = "с <b>{teacher}</b>"
GROUP_FIELD_SEPARATOR = " "
GROUP_LESSON_SEPARATOR = "; "
GROUP_NO_WEEK = (
    "<tg-emoji emoji-id='5447644880824181073'>⚠️</tg-emoji> "
    "Расписание группы <b>{group}</b> на сегодня не опубликовано"
)
GROUP_NO_LESSONS = (
    "<tg-emoji emoji-id='5447644880824181073'>⚠️</tg-emoji> "
    "В расписании группы <b>{group}</b> на сегодня пар нет"
)
FAVORITE_NOTE = (
    "<blockquote><i><tg-emoji emoji-id='5337080053119336309'>👍</tg-emoji> "
    "Данная функция привязана к избранной группе <b>{group}</b></i></blockquote>"
)


def group_no_week_text(group_name: str) -> str:
    return GROUP_NO_WEEK.format(group=escape(group_name))


def favorite_note(group_name: str) -> str:
    return FAVORITE_NOTE.format(group=escape(group_name))


def _as_time(value: str) -> time:
    hours, minutes = value.split(":")
    return time(int(hours), int(minutes))


def _pairs() -> list[tuple[int, time, time]]:
    return [(number, _as_time(start), _as_time(end)) for number, start, end in PAIRS]


NUMBER_EMOJI: dict[int, tuple[str, str]] = {
    1: ("1️⃣", "5280621930624330782"),
    2: ("2️⃣", "5278338962232980244"),
    3: ("3️⃣", "5278485905949077269"),
    4: ("4️⃣", "5280724906760218097"),
    5: ("5️⃣", "5280603805862342368"),
    6: ("6️⃣", "5278468017410289365"),
    7: ("7️⃣", "5278714123331316540"),
    8: ("8️⃣", "5278639150382198503"),
}


FOOD_EMOJI: tuple[tuple[str, str], ...] = (
    ("🍕", "5391076192986114388"),
    ("🍔", "5390902452969057182"),
    ("🥪", "5391091788012364293"),
    ("🥟", "5388673532446156838"),
    ("🍜", "4918197716716095290"),
    ("🍎", "5120811725163071377"),
    ("☕", "5121099406367525288"),
    ("🍩", "5127902514305305157"),
    ("🍪", "5127421258924820994"),
    ("🥐", "4918098490086656159"),
    ("🍫", "4918300641312376626"),
)


def _break_line(minutes: int, emoji_pair: tuple[str, str]) -> str:
    emoji, emoji_id = emoji_pair
    return (
        f"<tg-emoji emoji-id='{emoji_id}'>{emoji}</tg-emoji> "
        f"Перемена {minutes} мин"
    )


def _break_emojis(count: int) -> list[tuple[str, str]]:
    if count <= 0:
        return []
    if count <= len(FOOD_EMOJI):
        return random.sample(FOOD_EMOJI, count)
    pool = list(FOOD_EMOJI)
    random.shuffle(pool)
    return [pool[index % len(pool)] for index in range(count)]


INTRO = (
    "Расписание занятий для своей группы вы можете увидеть в "
    "<a href='https://lk.ulstu.ru'>личном кабинете на официальном сайте УлГТУ</a> "
    "(<i>как туда добраться, можно узнать в разделе «"
    "<tg-emoji emoji-id='5321275372333979355'>📍</tg-emoji> <b>Навигация</b>»</i>) или же <b>с нашим ботом</b>, где, кстати говоря, можно узнать и сведения о занятиях конкретных преподавателей! "
    "Ниже представлено расписание <b>перемен</b> и <b>звонков</b> — оно "
    "<u>едино</u> для всех."
)


def schedule_text(with_breaks: bool = False) -> str:
    pairs = _pairs()
    lines = [
        "<tg-emoji emoji-id='5458603043203327669'>🔔</tg-emoji> <b>Звонки</b>",
        "",
        INTRO,
        "",
    ]
    breaks = _break_emojis(len(pairs) - 1) if with_breaks else []

    for index, (number, start, end) in enumerate(pairs):
        emoji, emoji_id = NUMBER_EMOJI[number]
        lines.append(
            f"<tg-emoji emoji-id='{emoji_id}'>{emoji}</tg-emoji> "
            f"<b>{start.strftime('%H:%M')} — {end.strftime('%H:%M')}</b>"
        )
        if breaks and index < len(breaks):
            _, next_start, _ = pairs[index + 1]
            minutes = int(
                (
                    datetime.combine(samara_today_date(), next_start)
                    - datetime.combine(samara_today_date(), end)
                ).total_seconds()
                // 60
            )
            lines.append(_break_line(minutes, breaks[index]))
    lines.append("")
    lines.append(
        "<blockquote><tg-emoji emoji-id='5422439311196834318'>💡</tg-emoji> Пары идут почти <b>полтора часа</b> (<i>80 минут</i>), между ними — перемены. Нажмите кнопку ниже, чтобы узнать, <b>сколько осталось</b> до ближайшей пары/перемены.</blockquote>"
    )
    return "\n".join(lines)


def _format_left(delta_seconds: int) -> str:
    minutes, seconds = divmod(max(0, delta_seconds), 60)
    if minutes >= 60:
        hours, minutes = divmod(minutes, 60)
        return f"{hours} ч {minutes} мин"
    if minutes:
        return f"{minutes} мин {seconds:02d} с"
    return f"{seconds} с"


def _pair_hint(left: int) -> str:
    minutes = left // 60
    if minutes >= 60:
        return "<b>Время ещё есть</b> — можно спокойно досидеть пару."
    if minutes >= 30:
        return "Время пролетит <b>незаметно</b> — держитесь!"
    if minutes >= 10:
        return "Уже совсем <b>скоро</b> перемена!"
    return "Осталось <b>совсем чуть-чуть</b> — финишная прямая!"


def status_text(
    now: datetime | None = None,
    pair_numbers: set[int] | None = None,
    group_name: str | None = None,
    pair_details: dict[int, str] | None = None,
) -> str:
    now = now or samara_now()
    clock = now.time()

    if now.weekday() == 6 or pair_numbers == set():
        return JOKE_WEEKEND

    if pair_numbers is None and now.month in (6, 7, 8):
        return JOKE_SUMMER

    holiday = HOLIDAYS.get((now.month, now.day))
    if pair_numbers is None and holiday:
        return holiday

    if NIGHT_START <= clock < NIGHT_END:
        return JOKE_NIGHT

    pairs = _pairs()
    if pair_numbers is not None:
        pairs = [item for item in pairs if item[0] in pair_numbers]
        if not pairs:
            return GROUP_NO_LESSONS.format(
                group=escape(group_name) if group_name else ""
            )

    def detail(number: int) -> str:
        if not pair_details:
            return ""
        value = pair_details.get(number)
        return f" — {value}" if value else ""

    for number, start, end in pairs:
        if start <= clock < end:
            left = int(
                (
                    datetime.combine(now.date(), end)
                    - datetime.combine(now.date(), clock)
                ).total_seconds()
            )
            return (
                f"<tg-emoji emoji-id='5373098009640836781'>📚</tg-emoji> "
                f"<b>Идёт {number} пара</b>\n\n"
                f"<blockquote>До перемены: <b>{_format_left(left)}</b>"
                f"{detail(number)}</blockquote>\n"
                f"{_pair_hint(left)}"
            )

    for index in range(len(pairs) - 1):
        _, _, end = pairs[index]
        next_number, next_start, _ = pairs[index + 1]
        if end <= clock < next_start:
            left = int(
                (
                    datetime.combine(now.date(), next_start)
                    - datetime.combine(now.date(), clock)
                ).total_seconds()
            )
            return (
                f"<tg-emoji emoji-id='5395463497783983254'>☕</tg-emoji> "
                f"<b>Перемена</b>\n\n"
                f"<blockquote>До <b>{next_number}</b> пары: "
                f"<b>{_format_left(left)}</b>{detail(next_number)}</blockquote>\n"
                "<i>Успейте добежать до автомата с кофе.</i>"
            )

    first_start = pairs[0][1]
    last_end = pairs[-1][2]
    first_number = pairs[0][0]

    if clock < first_start:
        left = int(
            (
                datetime.combine(now.date(), first_start)
                - datetime.combine(now.date(), clock)
            ).total_seconds()
        )
        return (
            f"{JOKE_BEFORE}\n\n"
            f"<blockquote>До первой пары: <b>{_format_left(left)}</b>"
            f"{detail(first_number)}</blockquote>"
        )

    if clock >= last_end:
        return JOKE_AFTER

    return JOKE_AFTER