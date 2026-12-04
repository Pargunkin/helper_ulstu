"""Карта кампуса: корпуса, этажи и площадки."""

from aiogram import F, Router, types

from data.navigation import (
    AUDITORIUMS_INFO,
    BUILDING_INFO,
    BUILDINGS,
    FLOOR_TEXT,
    MAP_MENU_TEXT,
    PLACES,
    auditoriums_images,
    campus_images,
    existing,
    floor_images,
    place_images,
)
from handlers.logic.common import send_text_menu
from services.keyboards import (
    get_auditoriums_keyboard,
    get_floor_keyboard,
    get_map_keyboard,
    get_place_keyboard,
)
from services.media import send_cached_album, send_cached_photo
from services.utils import safe_answer

router = Router()


async def send_navigation_media(
    message: types.Message,
    images: list[str],
    text: str,
    keyboard,
) -> None:
    """Одно фото, альбом или текст — в зависимости от того, что есть на диске."""
    if not images:
        await send_text_menu(message, text, keyboard)
    elif len(images) == 1:
        await send_cached_photo(message, images[0], text, keyboard)
    else:
        await send_cached_album(message, images, text, keyboard)


async def show_floor(
    message: types.Message,
    building: str,
    floor: int,
) -> None:
    title, floors, per_row = BUILDINGS[building]
    images = existing(floor_images(building, floor))
    header = (
        "<tg-emoji emoji-id='5264733042710181045'>🏢</tg-emoji> "
        f"<b>{title}</b> <tg-emoji emoji-id='5368296025750542408'>🔫</tg-emoji> {floor} этаж"
    )
    if images:
        text = f"{header}\n\n{BUILDING_INFO[building]}"
    else:
        text = f"{FLOOR_TEXT.format(building=title, floor=floor)}\n\n{BUILDING_INFO[building]}"
    await send_navigation_media(
        message,
        images,
        text,
        get_floor_keyboard(
            building,
            floor,
            floors,
            per_row,
            with_auditoriums=building in {"3", "6"},
        ),
    )


@router.callback_query(F.data == "student_map", F.message.chat.type == "private")
async def process_map(callback: types.CallbackQuery) -> None:
    await send_navigation_media(
        callback.message,
        existing(campus_images()),
        MAP_MENU_TEXT,
        get_map_keyboard(),
    )
    await safe_answer(callback)


@router.callback_query(F.data.startswith("map_building_"), F.message.chat.type == "private")
async def process_map_building(callback: types.CallbackQuery) -> None:
    building = callback.data.removeprefix("map_building_")
    if building not in BUILDINGS:
        await safe_answer(callback)
        return

    await show_floor(callback.message, building, 1)
    await safe_answer(callback)


@router.callback_query(F.data == "map_auditoriums", F.message.chat.type == "private")
async def process_map_auditoriums(callback: types.CallbackQuery) -> None:
    images = existing(auditoriums_images())
    text = (
        "<tg-emoji emoji-id='5190741648237161191'>🚪</tg-emoji> "
        f"<b>Аудитории 1–5</b>\n\n{AUDITORIUMS_INFO}"
    )
    await send_navigation_media(
        callback.message,
        images,
        text,
        get_auditoriums_keyboard(),
    )
    await safe_answer(callback)


@router.callback_query(F.data.startswith("map_floor_"), F.message.chat.type == "private")
async def process_map_floor(callback: types.CallbackQuery) -> None:
    _, _, building, raw_floor = callback.data.split("_")
    if building not in BUILDINGS or not raw_floor.isdigit():
        await safe_answer(callback)
        return

    _, floors, _ = BUILDINGS[building]
    floor = max(1, min(floors, int(raw_floor)))
    await show_floor(callback.message, building, floor)
    await safe_answer(callback)


@router.callback_query(F.data.startswith("map_place_"), F.message.chat.type == "private")
async def process_map_place(callback: types.CallbackQuery) -> None:
    place = callback.data.removeprefix("map_place_")
    if place not in PLACES:
        await safe_answer(callback)
        return

    title, icon, _, info = PLACES[place]
    images = existing(place_images(place))
    text = f"{icon} <b>{title}</b>\n\n{info}"
    await send_navigation_media(
        callback.message,
        images,
        text,
        get_place_keyboard(),
    )
    await safe_answer(callback)
