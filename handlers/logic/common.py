from aiogram import types
from aiogram.exceptions import TelegramBadRequest

from services.keyboards import get_main_menu
from services.media import send_cached_photo
from services.utils import delete_previous_bot_message
from state import storage as app_state
from system import config


async def send_text_menu(
    message: types.Message,
    text: str,
    keyboard,
    disable_web_page_preview: bool = True,
) -> None:
    await delete_previous_bot_message(message.bot, message.chat.id)
    sent_message = await message.answer(
        text=text,
        reply_markup=keyboard,
        disable_web_page_preview=disable_web_page_preview,
    )
    app_state.last_messages[message.chat.id] = sent_message.message_id


async def edit_text_menu(
    message: types.Message,
    text: str,
    keyboard,
    disable_web_page_preview: bool = True,
) -> None:
    try:
        await message.edit_text(
            text=text,
            reply_markup=keyboard,
            disable_web_page_preview=disable_web_page_preview,
        )
    except TelegramBadRequest as error:
        if "message is not modified" not in str(error).lower():
            raise
    app_state.last_messages[message.chat.id] = message.message_id


async def send_main_menu(
    message: types.Message, text: str, keep_previous: bool = False
) -> None:
    await send_cached_photo(
        message,
        config.IMG_BANNER,
        text,
        get_main_menu(),
        keep_previous=keep_previous,
    )
