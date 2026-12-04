"""Общие помощники отправки меню."""

from aiogram import types

from services.keyboards import get_main_menu
from services.media import send_cached_photo
from services.utils import delete_previous_bot_message
from state import storage as app_state
from system import config


async def send_text_menu(
    message: types.Message,
    text: str,
    keyboard,
    disable_web_page_preview: bool = False,
) -> None:
    await delete_previous_bot_message(message.bot, message.chat.id)
    sent_message = await message.answer(
        text=text,
        reply_markup=keyboard,
        disable_web_page_preview=disable_web_page_preview,
    )
    app_state.last_messages[message.chat.id] = sent_message.message_id


async def send_main_menu(message: types.Message, text: str) -> None:
    await send_cached_photo(message, config.IMG_BANNER, text, get_main_menu())
