"""Данные раздела «Карта»: корпуса, этажи и площадки кампуса.

Все схемы — строго JPEG. Достаточно заменить файл с тем же именем.
"""

from pathlib import Path

# Корпус: (название, количество этажей, этажей в ряду)
BUILDINGS: dict[str, tuple[str, int, int]] = {
    "3": ("Корпус 3", 4, 2),
    "5": ("Корпус 5", 4, 2),
    "6": ("Корпус 6", 9, 3),
}

BUILDING_INFO: dict[str, str] = {
    "3": (
        "<tg-emoji emoji-id='5257960214291823402'>📍</tg-emoji> <b>Адрес:</b> ул. Северный Венец, 32, корп. 3\n"
        "<tg-emoji emoji-id='5451636889717062286'>⚖️</tg-emoji> <b>В корпусе:</b> ФИСТ, ЭФ, РТФ, ГФ, Международный институт."
    ),
    "5": (
        "<tg-emoji emoji-id='5257960214291823402'>📍</tg-emoji> <b>Адрес:</b> ул. Северный Венец, 32, корп. 5\n"
        "<tg-emoji emoji-id='5451636889717062286'>⚖️</tg-emoji> <b>В корпусе:</b> ЭФ, СФ."
    ),
    "6": (
        "<tg-emoji emoji-id='5257960214291823402'>📍</tg-emoji> <b>Адрес:</b> ул. Северный Венец, 32, корп. 6\n"
        "<tg-emoji emoji-id='5451636889717062286'>⚖️</tg-emoji> <b>В корпусе:</b> все факультеты, административные подразделения."
    ),
}

# Площадка: (название, эмодзи, изображения, описание)
PLACES: dict[str, tuple[str, str, tuple[str, ...], str]] = {
    "sport_new": (
        "«Новый» спортзал",
        "<tg-emoji emoji-id='5355323708393172146'>🏋️</tg-emoji>",
        ("media/navigation/place_sport_new.jpg",),
        (
            "<tg-emoji emoji-id='5440539497383087970'>💈</tg-emoji> <b>Большой игровой зал:</b> здесь проходят занятия по <b>баскетболу</b>, <b>волейболу</b> и <b>танцам</b>. Рядом с ним находится бассейн «<b>Северная волна</b>»"
        ),
    ),
    "sport_old": (
        "«Старый» спортзал",
        "<tg-emoji emoji-id='5357428500066249385'>🏋️</tg-emoji>",
        ("media/navigation/place_sport_old.jpg",),
        (
            "Зал используется для абсолютно разных <b>видов деятельности</b>, просто он <b>постарее</b>."
        ),
    ),
    "tarelka": (
        "Фойе РЦНТК «Тарелка»",
        "<tg-emoji emoji-id='5319139188744936824'>🛸</tg-emoji>",
        (
            "media/navigation/place_tarelka_floor_1.jpg",
            "media/navigation/place_tarelka_floor_2.jpg",
        ),
        (
            "<tg-emoji emoji-id='5257960214291823402'>📍</tg-emoji> <b>Адрес:</b> ул. Северный Венец, 32, корп. 6\n"
            "<tg-emoji emoji-id='5451636889717062286'>⚖️</tg-emoji> <b>В корпусе:</b> Региональный центр науки, техники и культуры УлГТУ имени Т. Л. Стениной, Студенческий клуб, Дом интернета."
        ),
    ),
}

CAMPUS_IMAGES = ("media/navigation/campus.jpg",)

AUDITORIUMS_IMAGES = (
    "media/navigation/auditoriums_floor_1.jpg",
    "media/navigation/auditoriums_floor_2.jpg",
)

MAP_MENU_TEXT = (
    "<tg-emoji emoji-id='5235794253149394263'>🗺️</tg-emoji> <b>Карта</b>\n\n"
    "<tg-emoji emoji-id='5323435569085172967'>🏛</tg-emoji> <b>Деканат</b> находится в <i>третьем корпусе</i>, на <i>четвёртом этаже</i>, в <i>415–ом кабинете</i>\n"
    "<tg-emoji emoji-id='5433635625217563352'>💊</tg-emoji> <b>Медпункт</b> находится в <i>шестом корпусе</i>, на <i>четвёртом этаже</i>, в <i>410–ом кабинете</i>\n\n"
    "Выберите <b>корпус</b> или <b>площадку</b>. Внутри корпусов — <b>этажи</b>, а на этажах будут <b>схемы аудиторий</b>."
)



FLOOR_TEXT = (
    "<tg-emoji emoji-id='5264733042710181045'>🏢</tg-emoji> <b>{building}</b> <tg-emoji emoji-id='5368296025750542408'>🔫</tg-emoji> {floor} этаж\n\n"
    "<i>Здесь будет схема этажа: аудитории, лестницы и выходы...</i>"
)



AUDITORIUMS_INFO = (
    "<tg-emoji emoji-id='5451636889717062286'>⚖️</tg-emoji> <b>В корпусе:</b> лекционные аудитории №1–5, СтудПрофКом, Центр патриотического воспитания."
)




def campus_images() -> tuple[str, ...]:
    return CAMPUS_IMAGES


def auditoriums_images() -> tuple[str, ...]:
    return AUDITORIUMS_IMAGES


def floor_images(building: str, floor: int) -> tuple[str, ...]:
    return (f"media/navigation/building_{building}_floor_{floor}.jpg",)


def place_images(place: str) -> tuple[str, ...]:
    return PLACES[place][2]


def existing(images: tuple[str, ...]) -> list[str]:
    return [path for path in images if Path(path).is_file()]

AUDITORIUMS_TITLE = (
    "<tg-emoji emoji-id='5190741648237161191'>🚪</tg-emoji> <b>Аудитории 1–5</b>"
)
