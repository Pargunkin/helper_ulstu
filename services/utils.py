import logging
import time

from aiogram import Bot, types

from state import storage as bot_state


async def safe_delete(message: types.Message) -> None:
    try:
        if (
            message.chat.type == "private"
            and message.from_user
            and message.from_user.id == message.chat.id
        ):
            if message.chat.id not in bot_state.saved_first_messages:
                bot_state.saved_first_messages[message.chat.id] = True
                return

        await message.delete()
    except Exception:
        logging.debug(
            "Не удалось удалить сообщение %s в чате %s.",
            message.message_id,
            message.chat.id,
            exc_info=True,
        )


async def safe_answer(callback: types.CallbackQuery) -> None:
    try:
        await callback.answer()
    except Exception:
        logging.debug("Не удалось ответить на callback.", exc_info=True)


async def delete_previous_bot_message(bot: Bot, chat_id: int) -> None:
    message_ids = bot_state.last_messages.get(chat_id)

    if not message_ids:
        return

    if isinstance(message_ids, list):
        ids_to_delete = message_ids
    else:
        ids_to_delete = [message_ids]

    for message_id in ids_to_delete:
        try:
            await bot.delete_message(chat_id=chat_id, message_id=message_id)
        except Exception:
            logging.debug(
                "Не удалось удалить предыдущее сообщение %s в чате %s.",
                message_id,
                chat_id,
                exc_info=True,
            )

    bot_state.last_messages.pop(chat_id, None)


_cooldowns: dict[tuple[int, str], float] = {}


def cooldown_left(key_id: int, name: str, seconds: float) -> int:
    """Возвращает остаток кулдауна в секундах; 0 — действие разрешено."""
    now = time.monotonic()
    last = _cooldowns.get((key_id, name), 0.0)
    left = seconds - (now - last)
    if left > 0:
        return int(left) + 1
    _cooldowns[(key_id, name)] = now
    return 0


def cleanup_cooldowns(max_age: float = 3600) -> int:
    """Удаляет старые записи кулдаунов."""
    now = time.monotonic()
    stale = [k for k, t in _cooldowns.items() if now - t > max_age]
    for key in stale:
        _cooldowns.pop(key, None)
    return len(stale)


def cooldown_reset(key_id: int, name: str) -> None:
    """Снимает кулдаун (например, если запрос не дошёл до сервиса)."""
    _cooldowns.pop((key_id, name), None)
