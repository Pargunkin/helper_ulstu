import asyncio
import logging
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from aiogram import BaseMiddleware, Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import Update

from data.menu import MAIN_MENU_TEXT
from data.onboarding.texts import ONBOARDING_TEXT
from services import reputation
from services.cache import close as close_media_cache
from services.weather_client import close_session as close_weather
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError

from services.keyboards import get_onboarding_keyboard
from services.utils import (
    cleanup_cooldowns,
    cooldown_left,
    delete_previous_bot_message,
    safe_answer,
    safe_delete,
)
from state import storage as app_state
from state.storage import close_db as close_bot_storage, purge_old_anon
from system import config
from handlers.anon import router as anon_router
from handlers.commands import router as commands_router
from handlers.logic.common import send_main_menu
from system.console import (
    ColorFormatter,
    DropGroupUpdateLogsFilter,
    SUPPRESS_UPDATE_LOG,
    StatsFilter,
    StatusBar,
    play_banner,
    play_intro,
    print_goodbye,
)
from handlers.faq import router as faq_router
from handlers.logic import router as logic_router


def configure_logging() -> None:
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)

    for handler in logger.handlers[:]:
        logger.removeHandler(handler)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(ColorFormatter())
    console_handler.addFilter(DropGroupUpdateLogsFilter())
    console_handler.addFilter(StatsFilter())
    logger.addHandler(console_handler)

    logging.getLogger("aiogram.event").setLevel(logging.INFO)


class IgnoreGroupSpamMiddleware(BaseMiddleware):
    def __init__(self, admin_group_id: int) -> None:
        self.admin_group_id = admin_group_id

    @staticmethod
    def _chat_id(event: Update) -> int | None:
        for attribute in (
            "message",
            "edited_message",
            "callback_query",
            "channel_post",
            "edited_channel_post",
        ):
            obj = getattr(event, attribute, None)
            if obj is None:
                continue
            chat = getattr(obj, "chat", None)
            if chat is None:
                nested = getattr(obj, "message", None)
                chat = getattr(nested, "chat", None)
            if chat is not None:
                return chat.id
        return None

    async def __call__(self, handler, event: Update, data: dict):
        if self._chat_id(event) == self.admin_group_id:
            SUPPRESS_UPDATE_LOG.set(True)

        message = event.message

        if (
            message is not None
            and message.chat.id == self.admin_group_id
            and message.reply_to_message is None
        ):
            return None

        return await handler(event, data)


_alert_tasks: set[asyncio.Task] = set()


class ErrorAlertMiddleware(BaseMiddleware):
    """Логирует необработанные ошибки и шлёт один алерт в минуту."""

    def __init__(self, bot: Bot, admin_group_id: int) -> None:
        self.bot = bot
        self.admin_group_id = admin_group_id

    _BENIGN = (
        "message is not modified",
        "query is too old",
        "message to delete not found",
        "message can't be deleted",
        "message can't be edited",
    )

    @staticmethod
    def _is_benign(exception: Exception) -> bool:
        if isinstance(exception, TelegramForbiddenError):
            return True
        if not isinstance(exception, TelegramBadRequest):
            return False
        text = str(exception).lower()
        return any(fragment in text for fragment in ErrorAlertMiddleware._BENIGN)

    async def _send_alert(self, exception: Exception) -> None:
        try:
            await self.bot.send_message(
                chat_id=self.admin_group_id,
                text=(
                    "⚠️ <b>Ошибка в боте</b>\n"
                    f"<code>{type(exception).__name__}</code>"
                ),
            )
        except Exception:
            logging.debug("Не удалось отправить алерт об ошибке.", exc_info=True)

    async def __call__(self, handler, event, data):
        try:
            return await handler(event, data)
        except Exception as exception:
            if self._is_benign(exception):
                logging.debug("Ожидаемая ошибка Telegram: %s", exception)
                return None
            if not cooldown_left(0, "error_alert", 60):
                task = asyncio.create_task(self._send_alert(exception))
                _alert_tasks.add(task)
                task.add_done_callback(_alert_tasks.discard)
            raise


class ClearStaleStateMiddleware(BaseMiddleware):
    """Сбрасывает ввод (никнейм и т.п.), если ушли по другой кнопке."""

    async def __call__(self, handler, event, data):
        state = data.get("state")
        callback_data = getattr(event, "data", "") or ""
        if state is not None and not callback_data.startswith(
            ("leaders_", "anon_read")
        ):
            await state.clear()
            data["raw_state"] = None
        return await handler(event, data)


class ReputationMiddleware(BaseMiddleware):
    """Начисляет очки за ежедневный вход и посещение разделов."""

    async def __call__(self, handler, event, data):
        user = getattr(event, "from_user", None)
        if user is not None and not user.is_bot:
            chat = getattr(event, "chat", None)
            if chat is None:
                message = getattr(event, "message", None)
                chat = getattr(message, "chat", None)
            if chat is not None and chat.type == "private":
                try:
                    reputation.touch(user.id, user.username, user.full_name)
                    reputation.register_day(user.id)
                    section = reputation.section_for(getattr(event, "data", None))
                    if section:
                        reputation.award_section(user.id, section)
                except Exception:
                    logging.exception("Не удалось начислить очки")
        return await handler(event, data)


class OnboardingMiddleware(BaseMiddleware):

    def __init__(self, bot: Bot) -> None:
        self.bot = bot
        self._locks: dict[int, asyncio.Lock] = {}

    async def __call__(self, handler, event: Update, data: dict):
        message = event.message
        callback = event.callback_query

        if message is not None:
            user = message.from_user
            chat = message.chat
        elif callback is not None:
            user = callback.from_user
            chat = callback.message.chat if callback.message else None
        else:
            return await handler(event, data)

        if user is None or user.is_bot or chat is None or chat.type != "private":
            return await handler(event, data)

        lock = self._locks.setdefault(chat.id, asyncio.Lock())
        async with lock:
            return await self._process(
                handler, event, data, user, chat, message, callback
            )

    async def _process(self, handler, event, data, user, chat, message, callback):
        status = reputation.onboarding_status(user.id)
        if status == reputation.ONBOARDING_DONE:
            return await handler(event, data)

        if status == reputation.ONBOARDING_WARNED:
            if callback is not None and callback.data == "onboarding_done":
                await self._finish(callback)
                return None

            if callback is not None:
                await safe_answer(callback)
            elif message is not None:
                await safe_delete(message)
            await self._send_warning(chat.id)
            return None

        reputation.touch(user.id, user.username, user.full_name)
        reputation.set_onboarding_status(
            user.id, reputation.ONBOARDING_WARNED
        )

        if message is not None:
            await safe_delete(message)

        await self._send_warning(chat.id)

        if callback is not None:
            await safe_answer(callback)
        return None

    async def _send_warning(self, chat_id: int) -> None:
        await delete_previous_bot_message(self.bot, chat_id)
        sent = await self.bot.send_message(
            chat_id=chat_id,
            text=ONBOARDING_TEXT,
            reply_markup=get_onboarding_keyboard(),
        )
        app_state.last_messages[chat_id] = sent.message_id

    async def _finish(self, callback) -> None:
        reputation.set_onboarding_status(
            callback.from_user.id, reputation.ONBOARDING_DONE
        )
        await safe_answer(callback)
        if callback.message is None:
            return
        await send_main_menu(callback.message, MAIN_MENU_TEXT)


class ExitAnonOnCommandMiddleware(BaseMiddleware):
    """Любая команда, кроме /anon, сбрасывает FSM (и выходит из анонимного режима).

    raw_state тоже обнуляется: фильтры состояний читают именно его,
    а не state.get_state(), поэтому одного state.clear() недостаточно.
    """

    async def __call__(self, handler, event, data):
        text = getattr(event, "text", None)
        state = data.get("state")
        if (
            state is not None
            and text
            and text.startswith("/")
            and not text.startswith("/anon")
        ):
            await state.clear()
            data["raw_state"] = None

        return await handler(event, data)


async def main() -> None:
    settings = config.validate_config()
    purge_old_anon()

    storage = MemoryStorage()
    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dispatcher = Dispatcher(storage=storage)

    dispatcher.update.outer_middleware(
        IgnoreGroupSpamMiddleware(settings.admin_group_id)
    )

    dispatcher.update.outer_middleware(ErrorAlertMiddleware(bot, settings.admin_group_id))
    dispatcher.update.outer_middleware(OnboardingMiddleware(bot))
    dispatcher.message.outer_middleware(ReputationMiddleware())
    dispatcher.callback_query.outer_middleware(ClearStaleStateMiddleware())
    dispatcher.callback_query.outer_middleware(ReputationMiddleware())
    dispatcher.message.outer_middleware(ExitAnonOnCommandMiddleware())

    dispatcher.include_router(commands_router)
    dispatcher.include_router(anon_router)
    dispatcher.include_router(faq_router)
    dispatcher.include_router(logic_router)

    async def periodic_cleanup() -> None:
        while True:
            try:
                await asyncio.sleep(24 * 3600)
            except asyncio.CancelledError:
                return
            try:
                purge_old_anon()
                cleanup_cooldowns()
            except Exception:
                logging.exception("Ошибка периодической очистки")

    cleanup_task = asyncio.create_task(periodic_cleanup())

    status_bar = StatusBar()
    try:
        bot_info = await bot.get_me()

        started = time.perf_counter()
        await bot.get_me()
        ping_ms = round((time.perf_counter() - started) * 1000)

        await play_intro()
        printed_lines = await play_banner(
            bot_info,
            extras=[
                ("Пинг API", f"{ping_ms} ms"),
                ("Роутеры", str(len(dispatcher.sub_routers))),
            ],
        )
        status_bar.start(printed_lines)

        await bot.delete_webhook(drop_pending_updates=False)
        await dispatcher.start_polling(bot)
    finally:
        try:
            await status_bar.stop()
        except asyncio.CancelledError:
            pass
        cleanup_task.cancel()
        try:
            await cleanup_task
        except asyncio.CancelledError:
            pass
        await close_weather()
        close_bot_storage()
        close_media_cache()
        reputation.close()
        await bot.session.close()


if __name__ == "__main__":
    configure_logging()

    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print_goodbye()
    except config.ConfigurationError as error:
        logging.error("%s", error)
    except Exception:
        logging.exception("Бот завершился из-за необработанной ошибки.")