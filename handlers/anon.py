import html
import logging
import time

from aiogram import F, Router, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from data.anon.texts import (
    ANON_DELIVERY_ERROR,
    ANON_END_DELETE_ERROR,
    ANON_END_DONE,
    ANON_GROUP_MESSAGE,
    ANON_LIMIT_REACHED,
    ANON_READ_DONE,
    ANON_REPLY,
    ANON_REPLY_MEDIA,
    ANON_SENT,
    ANON_SERVER_ERROR,
    ANON_TEXT_ONLY,
    ANON_TOO_SHORT,
    ANON_WELCOME,
)
from services import reputation
from handlers.logic.common import send_text_menu
from services.keyboards import (
    get_anon_welcome_keyboard,
    get_back_menu,
    get_end_dialog_button,
    get_read_button,
)
from services.utils import delete_previous_bot_message, safe_answer, safe_delete
from state import storage as bot_state
from system import config


router = Router()


class AnonState(StatesGroup):
    waiting_for_question = State()


@router.message(Command("anon"), F.chat.type == "private")
async def cmd_anon(message: types.Message, state: FSMContext) -> None:
    await safe_delete(message)
    await delete_previous_bot_message(message.bot, message.chat.id)

    sent_message = await message.answer(
        text=ANON_WELCOME,
        reply_markup=get_anon_welcome_keyboard(),
        disable_web_page_preview=True,
    )
    bot_state.last_messages[message.chat.id] = sent_message.message_id
    await state.set_state(AnonState.waiting_for_question)


@router.callback_query(F.data == "anon_start", F.message.chat.type == "private")
async def process_anon_start(callback: types.CallbackQuery, state: FSMContext) -> None:
    await delete_previous_bot_message(callback.bot, callback.message.chat.id)

    sent_message = await callback.message.answer(
        text=ANON_WELCOME,
        reply_markup=get_anon_welcome_keyboard(faq_link=True),
        disable_web_page_preview=True,
    )
    bot_state.last_messages[callback.message.chat.id] = sent_message.message_id
    await state.set_state(AnonState.waiting_for_question)
    await safe_answer(callback)


@router.message(
    AnonState.waiting_for_question,
    F.chat.type == "private",
    F.text,
    ~F.text.startswith("/"),
)
async def process_anon_question(message: types.Message, state: FSMContext) -> None:
    user_id = message.from_user.id

    if len((message.text or "").strip()) < 5:
        await state.clear()
        await safe_delete(message)
        await send_text_menu(message, ANON_TOO_SHORT, get_back_menu())
        return

    unlimited = reputation.has_unlimited(user_id)
    slot_key = None
    if not unlimited:
        now = reputation.now()
        slot = "00" if now.minute < 30 else "30"
        slot_key = f"anon_slot:{now.strftime('%Y-%m-%dT%H')}:{slot}"
        if not reputation.consume(user_id, slot_key, 1):
            await state.clear()
            await safe_delete(message)
            await send_text_menu(message, ANON_LIMIT_REACHED, get_back_menu())
            return

        if not reputation.consume(user_id, "anon_day", 3):
            reputation.refund(user_id, slot_key)
            await state.clear()
            await safe_delete(message)
            await send_text_menu(message, ANON_LIMIT_REACHED, get_back_menu())
            return

    user_question = html.escape((message.text or "")[:1000])

    try:
        group_msg = await message.bot.send_message(
            chat_id=config.ADMIN_GROUP_ID,
            text=ANON_GROUP_MESSAGE.format(question=user_question),
            reply_markup=get_end_dialog_button(),
        )
    except Exception:
        logging.exception("Не удалось отправить анонимный вопрос в группу разработчиков.")
        if not unlimited:
            reputation.refund(user_id, slot_key)
            reputation.refund(user_id, "anon_day")

        await state.clear()
        try:
            await safe_delete(message)
            await send_text_menu(message, ANON_SERVER_ERROR, get_back_menu())
        except Exception:
            logging.exception("Не удалось сообщить пользователю об ошибке отправки вопроса.")

        return

    try:
        bot_state.anon_threads[group_msg.message_id] = user_id
        bot_state.anon_created[group_msg.message_id] = int(time.time())
        bot_state.anon_replies[group_msg.message_id] = []
    except Exception:
        logging.exception("Не удалось сохранить тред анонимного вопроса")
        if not unlimited:
            reputation.refund(user_id, slot_key)
            reputation.refund(user_id, "anon_day")
        await state.clear()
        await safe_delete(message)
        await send_text_menu(message, ANON_SERVER_ERROR, get_back_menu())
        return

    try:
        reputation.add_points(user_id, 3)
    except Exception:
        logging.exception("Не удалось начислить очки за анонимный вопрос")

    await state.clear()
    await safe_delete(message)
    await delete_previous_bot_message(message.bot, message.chat.id)

    try:
        sent_message = await message.answer(
            ANON_SENT,
            reply_markup=get_back_menu(),
            disable_web_page_preview=True,
        )
        bot_state.last_messages[message.chat.id] = sent_message.message_id
    except Exception:
        logging.exception(
            "Вопрос доставлен в группу, но не удалось отправить подтверждение пользователю."
        )


@router.message(
    AnonState.waiting_for_question,
    F.chat.type == "private",
)
async def handle_unexpected_anon_input(
    message: types.Message,
    state: FSMContext,
) -> None:
    await state.clear()
    try:
        await safe_delete(message)
        await send_text_menu(message, ANON_TEXT_ONLY, get_back_menu())
    except Exception:
        logging.exception(
            "Не удалось попросить пользователя отправить текстовый анонимный вопрос."
        )


@router.message(F.chat.id == config.ADMIN_GROUP_ID, F.reply_to_message)
async def handle_admin_reply(message: types.Message) -> None:
    replied_msg_id = message.reply_to_message.message_id
    student_id = bot_state.anon_threads.get(replied_msg_id)

    if not student_id:
        return

    if replied_msg_id in bot_state.anon_replies:
        bot_state.anon_replies[replied_msg_id] = [
            *bot_state.anon_replies[replied_msg_id],
            message.message_id,
        ]

    if message.text:
        reply_text = message.html_text
    else:
        reply_text = ANON_REPLY_MEDIA

    try:
        await message.bot.send_message(
            chat_id=student_id,
            text=ANON_REPLY.format(reply=reply_text),
            reply_markup=get_read_button(),
        )
    except Exception:
        logging.exception("Не удалось отправить ответ разработчика пользователю.")
        try:
            await message.reply(
                ANON_DELIVERY_ERROR,
                disable_web_page_preview=True,
            )
        except Exception:
            logging.exception("Не удалось сообщить разработчику об ошибке доставки ответа.")

        return

    try:
        custom_reaction = types.ReactionTypeCustomEmoji(
            custom_emoji_id="5461117441612462242"
        )
        await message.react([custom_reaction])
    except Exception:
        logging.debug(
            "Не удалось поставить пользовательскую реакцию; пробуем стандартную.",
            exc_info=True,
        )
        try:
            await message.react([types.ReactionTypeEmoji(emoji="👍")])
        except Exception:
            logging.debug("Не удалось поставить стандартную реакцию.", exc_info=True)


@router.callback_query(
    F.data == "anon_read",
    F.message.chat.type == "private",
)
async def process_anon_read(callback: types.CallbackQuery) -> None:
    await safe_delete(callback.message)
    if bot_state.last_messages.get(callback.from_user.id) == callback.message.message_id:
        bot_state.last_messages.pop(callback.from_user.id, None)

    try:
        await callback.answer(ANON_READ_DONE)
    except Exception:
        logging.debug("Не удалось ответить на callback anon_read.", exc_info=True)


@router.callback_query(
    F.data == "end_dialog",
    F.message.chat.id == config.ADMIN_GROUP_ID,
)
async def process_end_dialog(callback: types.CallbackQuery) -> None:
    group_msg_id = callback.message.message_id

    try:
        await callback.message.delete()
    except Exception:
        logging.exception("Не удалось удалить оригинальный вопрос из группы.")
        await callback.answer(
            ANON_END_DELETE_ERROR,
            show_alert=True,
        )
        return

    replies = bot_state.anon_replies.get(group_msg_id, [])
    for msg_id in replies:
        try:
            await callback.bot.delete_message(
                chat_id=config.ADMIN_GROUP_ID,
                message_id=msg_id,
            )
        except Exception:
            logging.debug(
                "Не удалось удалить сообщение ответа %s из группы.",
                msg_id,
                exc_info=True,
            )

    bot_state.anon_threads.pop(group_msg_id, None)
    bot_state.anon_created.pop(group_msg_id, None)
    bot_state.anon_replies.pop(group_msg_id, None)

    await callback.answer(ANON_END_DONE)