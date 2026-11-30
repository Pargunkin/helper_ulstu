import logging

from aiogram import F, Router, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import FSInputFile

from data.menu import (
    DOCS_MENU_TEXT,
    MAIN_MENU_TEXT,
    NAV_MENU_TEXT,
    RESOURCES_MENU_TEXT,
    STUDENT_MENU_TEXT,
)
from data.bells import schedule_text, status_text
from data.emoji import ICON_BOOK, ICON_NAV, ICON_RESOURCES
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
from data.stubs import STUB_TEXTS
from services.cache import MEDIA_CACHE
from services.media import send_cached_album
from services.keyboards import (
    get_auditoriums_keyboard,
    get_back_keyboard,
    get_back_menu,
    get_bell_keyboard,
    get_bell_status_keyboard,
    get_floor_keyboard,
    get_main_menu,
    get_map_keyboard,
    get_place_keyboard,
    get_student_back_keyboard,
    get_student_docs_keyboard,
    get_student_menu,
    get_student_nav_keyboard,
    get_student_resources_keyboard,
)
from services.utils import delete_previous_bot_message, safe_answer, safe_delete
from state import storage as app_state
from system import config


router = Router()


async def send_cached_photo(
    message: types.Message,
    filename: str,
    caption: str,
    keyboard,
) -> None:
    await delete_previous_bot_message(message.bot, message.chat.id)

    try:
        sent_message = None

        if filename in MEDIA_CACHE:
            try:
                sent_message = await message.answer_photo(
                    photo=MEDIA_CACHE[filename],
                    caption=caption,
                    reply_markup=keyboard,
                )
                logging.info("[CACHE] Файл '%s' отправлен из кэша.", filename)
            except Exception:
                logging.warning(
                    "[CACHE] file_id для '%s' устарел, перезагружаю файл.", filename
                )
                MEDIA_CACHE.pop(filename, None)

        if sent_message is None:
            photo = FSInputFile(filename)
            sent_message = await message.answer_photo(
                photo=photo,
                caption=caption,
                reply_markup=keyboard,
            )
            MEDIA_CACHE[filename] = sent_message.photo[-1].file_id
            logging.info("[CACHE] Файл '%s' загружен.", filename)

        app_state.last_messages[message.chat.id] = sent_message.message_id
    except Exception:
        logging.exception("Ошибка при отправке медиа '%s'.", filename)
        sent_message = await message.answer(text=caption, reply_markup=keyboard)
        app_state.last_messages[message.chat.id] = sent_message.message_id


async def send_text_menu(
    message: types.Message,
    text: str,
    keyboard,
) -> None:
    await delete_previous_bot_message(message.bot, message.chat.id)
    sent_message = await message.answer(text=text, reply_markup=keyboard)
    app_state.last_messages[message.chat.id] = sent_message.message_id


async def send_main_menu(message: types.Message, text: str) -> None:
    await send_cached_photo(message, config.IMG_BANNER, text, get_main_menu())


@router.message(Command("start"), F.chat.type == "private")
async def cmd_start(message: types.Message, state: FSMContext) -> None:
    await state.clear()
    await safe_delete(message)
    await send_main_menu(message, MAIN_MENU_TEXT)


@router.callback_query(F.data == "menu_student", F.message.chat.type == "private")
async def process_student(callback: types.CallbackQuery) -> None:
    await send_text_menu(
        callback.message,
        STUDENT_MENU_TEXT,
        get_student_menu(),
    )
    await safe_answer(callback)


@router.callback_query(F.data == "student_nav", F.message.chat.type == "private")
async def process_student_nav(callback: types.CallbackQuery) -> None:
    await send_text_menu(
        callback.message,
        NAV_MENU_TEXT,
        get_student_nav_keyboard(),
    )
    await safe_answer(callback)


def _bell_breaks(chat_id: int) -> bool:
    return bool(app_state.bell_breaks.get(chat_id, 0))


@router.callback_query(F.data == "student_bell", F.message.chat.type == "private")
async def process_bell(callback: types.CallbackQuery) -> None:
    chat_id = callback.message.chat.id
    with_breaks = _bell_breaks(chat_id)
    await send_text_menu(
        callback.message,
        schedule_text(with_breaks),
        get_bell_keyboard(with_breaks),
    )
    await safe_answer(callback)


@router.callback_query(F.data == "bell_breaks_toggle", F.message.chat.type == "private")
async def process_bell_breaks_toggle(callback: types.CallbackQuery) -> None:
    chat_id = callback.message.chat.id
    with_breaks = not _bell_breaks(chat_id)
    app_state.bell_breaks[chat_id] = int(with_breaks)

    text = schedule_text(with_breaks)
    keyboard = get_bell_keyboard(with_breaks)
    try:
        await callback.message.edit_text(text=text, reply_markup=keyboard)
    except Exception:
        logging.debug("Не удалось обновить расписание на месте.", exc_info=True)
        await send_text_menu(callback.message, text, keyboard)
    await safe_answer(callback)


@router.callback_query(F.data == "bell_now", F.message.chat.type == "private")
async def process_bell_now(callback: types.CallbackQuery) -> None:
    await send_text_menu(
        callback.message,
        status_text(),
        get_bell_status_keyboard(),
    )
    await safe_answer(callback)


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


@router.callback_query(F.data == "student_docs", F.message.chat.type == "private")
async def process_student_docs(callback: types.CallbackQuery) -> None:
    await send_text_menu(
        callback.message,
        DOCS_MENU_TEXT,
        get_student_docs_keyboard(),
    )
    await safe_answer(callback)


@router.callback_query(F.data == "student_resources", F.message.chat.type == "private")
async def process_student_resources(callback: types.CallbackQuery) -> None:
    await send_text_menu(
        callback.message,
        RESOURCES_MENU_TEXT,
        get_student_resources_keyboard(),
    )
    await safe_answer(callback)


@router.callback_query(F.data == "menu_main", F.message.chat.type == "private")
async def process_back(callback: types.CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    # Удаляем сообщение с кнопкой, чтобы оно не зависло
    await safe_delete(callback.message)
    await send_main_menu(callback.message, MAIN_MENU_TEXT)
    await safe_answer(callback)


@router.callback_query(
    F.data.in_(set(STUB_TEXTS)),
    F.message.chat.type == "private",
)
async def process_stubs(callback: types.CallbackQuery) -> None:
    if callback.data == "student_site":
        keyboard = get_back_keyboard("Назад в навигацию", "student_nav", ICON_NAV)
    elif callback.data.startswith("docs_"):
        keyboard = get_back_keyboard("Назад в документы", "student_docs", ICON_BOOK)
    elif callback.data in {"student_software", "student_contacts", "student_center"}:
        keyboard = get_back_keyboard("Назад в ресурсы", "student_resources", ICON_RESOURCES)
    elif callback.data.startswith("student_"):
        keyboard = get_student_back_keyboard()
    else:
        keyboard = get_back_menu()

    await send_text_menu(
        callback.message,
        STUB_TEXTS.get(callback.data, "Этот раздел в разработке."),
        keyboard,
    )
    await safe_answer(callback)


@router.message(F.chat.type == "private")
async def catch_all_messages(message: types.Message, state: FSMContext) -> None:
    await state.clear()
    await safe_delete(message)
    await send_main_menu(message, MAIN_MENU_TEXT)