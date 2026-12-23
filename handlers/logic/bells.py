import logging

from aiogram import F, Router, types

from data.bells import schedule_text, status_text
from handlers.logic.common import send_text_menu
from services.keyboards import (
    get_bell_command_keyboard,
    get_bell_keyboard,
    get_bell_status_keyboard,
)
from services.utils import safe_answer
from state import storage as app_state

router = Router()


def _bell_breaks(chat_id: int) -> bool:
    return bool(app_state.bell_breaks.get(chat_id, 0))


@router.callback_query(F.data.in_({"student_bell", "pairs_bell"}), F.message.chat.type == "private")
async def process_bell(callback: types.CallbackQuery) -> None:
    chat_id = callback.message.chat.id
    with_breaks = _bell_breaks(chat_id)
    await send_text_menu(
        callback.message,
        schedule_text(with_breaks),
        get_bell_keyboard(with_breaks, from_pairs=callback.data == "pairs_bell"),
    )
    await safe_answer(callback)


@router.callback_query(
    F.data.in_({"bell_breaks_toggle", "pairs_bell_breaks_toggle"}),
    F.message.chat.type == "private",
)
async def process_bell_breaks_toggle(callback: types.CallbackQuery) -> None:
    chat_id = callback.message.chat.id
    with_breaks = not _bell_breaks(chat_id)
    app_state.bell_breaks[chat_id] = int(with_breaks)

    text = schedule_text(with_breaks)
    keyboard = get_bell_keyboard(with_breaks, from_pairs=callback.data == "pairs_bell_breaks_toggle")
    try:
        await callback.message.edit_text(text=text, reply_markup=keyboard)
    except Exception:
        logging.debug("Не удалось обновить расписание на месте.", exc_info=True)
        await send_text_menu(callback.message, text, keyboard)
    await safe_answer(callback)


@router.callback_query(F.data.in_({"bell_now", "pairs_bell_now"}), F.message.chat.type == "private")
async def process_bell_now(callback: types.CallbackQuery) -> None:
    await send_text_menu(
        callback.message,
        status_text(),
        get_bell_status_keyboard(from_pairs=callback.data == "pairs_bell_now"),
    )
    await safe_answer(callback)


@router.callback_query(F.data == "bell_now_command", F.message.chat.type == "private")
async def process_bell_now_command(callback: types.CallbackQuery) -> None:
    await send_text_menu(
        callback.message,
        status_text(),
        get_bell_command_keyboard(),
    )
    await safe_answer(callback)
