"""Вежливый ответ на неизвестные callback_data."""

from aiogram import F, Router, types

from services.utils import safe_answer

router = Router()


@router.callback_query(F.message.chat.type == "private")
async def process_unknown_callback(callback: types.CallbackQuery) -> None:
    await safe_answer(callback)
