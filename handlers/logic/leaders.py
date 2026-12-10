"""Экран «Лидеры»: согласие на публичность и страницы топа."""

import html
import re

from aiogram import F, Router, types
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from data.leaders.texts import (
    CONSENT_TEXT,
    LEADERS_EMPTY,
    LEADERS_HEADER,
    LEADERS_LEGEND,
    LEADERS_NO_PLACE,
    LEADERS_PAGE,
    LEADERS_ROW,
    LEADERS_RULES_TEXT,
    LEADERS_SELF,
    LEADERS_SELF_HIDDEN,
    NICKNAME_INVALID,
    NICKNAME_PROMPT,
    STREAK_TIERS,
)
from handlers.logic.common import send_text_menu
from services import reputation
from services.keyboards import (
    get_consent_keyboard,
    get_leaders_keyboard,
    get_rename_keyboard,
    get_nickname_error_keyboard,
    get_rules_keyboard,
)
from services.utils import delete_previous_bot_message, safe_answer, safe_delete

router = Router()


class RenameState(StatesGroup):
    waiting_for_name = State()

PER_PAGE = 10
MAX_NAME = 14
NAME_RE = re.compile(r"^[\w \-]{2,14}$")


def _streak_badge(streak: int) -> str:
    for threshold, emoji_id, fallback in STREAK_TIERS:
        if streak >= threshold:
            return f" <tg-emoji emoji-id='{emoji_id}'>{fallback}</tg-emoji>"
    return ""


def _short(text: str, limit: int = MAX_NAME) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 1] + "…"


def _legend_name(row: dict) -> str:
    """Имя для блока «Лучшая серия» — без обрезки, но с экранированием."""
    username = row["username"]
    if row["is_public"] and username:
        return (
            f"<a href='https://t.me/{html.escape(username)}'>"
            f"@{html.escape(username)}</a>"
        )
    if not row.get("name_custom"):
        return "Аноним"
    name = (row["display_name"] or "").strip()
    return html.escape(name) if name else "Аноним"


def _name_of(row: dict) -> str:
    username = row["username"]
    if row["is_public"] and username:
        return (
            f"<a href='https://t.me/{html.escape(username)}'>"
            f"{html.escape(_short('@' + username))}</a>"
        )
    if not row.get("name_custom"):
        return "Аноним"
    name = (row["display_name"] or "").strip()
    return html.escape(_short(name)) if name else "Аноним"


def _board_text(page: int, user_id: int) -> tuple[str, object, int]:
    total = reputation.ranked_count()
    total_pages = max(1, (total + PER_PAGE - 1) // PER_PAGE)
    page = max(0, min(page, total_pages - 1))

    rows = reputation.top(PER_PAGE, page * PER_PAGE)
    if rows:
        lines = [LEADERS_HEADER]
        if page == 0:
            best = reputation.top_by_streak()
            if best is not None and best["streak"] >= 14:
                legend = LEADERS_LEGEND.format(
                    streak=best["streak"],
                    name=_legend_name(best),
                    points=best["points"],
                )
                if best["streak"] > 14:
                    legend = legend.replace(" · ", " • ")
                lines.append(legend)
        for number, row in enumerate(rows, start=page * PER_PAGE + 1):
            name = _name_of(row) + _streak_badge(row["streak"])
            line = LEADERS_ROW.format(
                place=number,
                name=name,
                points=row["points"],
                streak=row["streak"],
            )
            if row["user_id"] == user_id or row["streak"] > 14:
                line = line.replace(" · ", " • ")
            if row["streak"] >= 14:
                plain = line.replace("<b>", "").replace("</b>", "")
                line = f"<b>{plain}</b>"
            if row["user_id"] == user_id:
                line = f"<blockquote>{line}</blockquote>"
            lines.append(line)
        text = "\n".join(lines)
        if total_pages > 1:
            text += "\n\n" + LEADERS_PAGE.format(page=page + 1, total=total_pages)
    else:
        text = LEADERS_EMPTY

    me = reputation.get(user_id)
    on_page = any(row["user_id"] == user_id for row in rows)
    if me and me["points"] > 0:
        if not on_page:
            template = LEADERS_SELF if me["is_public"] else LEADERS_SELF_HIDDEN
            text += template.format(
                place=reputation.rank(user_id),
                points=me["points"],
                streak=me["streak"],
            )
    elif not on_page:
        text += LEADERS_NO_PLACE

    is_public = bool(me and me["is_public"])
    return text, get_leaders_keyboard(
        page, total_pages, can_rename=not is_public, can_hide=is_public
    ), page


async def _show(message: types.Message, user_id: int, page: int = 0) -> None:
    text, keyboard, _ = _board_text(page, user_id)
    await send_text_menu(message, text, keyboard)


async def _edit_board(callback: types.CallbackQuery, page: int) -> None:
    text, keyboard, _ = _board_text(page, callback.from_user.id)
    try:
        await callback.message.edit_text(
            text=text,
            reply_markup=keyboard,
            disable_web_page_preview=True,
        )
        return
    except TelegramBadRequest as error:
        if "message is not modified" in str(error).lower():
            return
    await send_text_menu(callback.message, text, keyboard)


async def _entry(message: types.Message, user_id: int, state: FSMContext) -> None:
    if not reputation.consent_decided(user_id):
        await state.set_state(RenameState.waiting_for_name)
        await send_text_menu(message, CONSENT_TEXT, get_consent_keyboard())
        return
    await _show(message, user_id)


@router.message(Command("leaderboard"), F.chat.type == "private")
async def cmd_leaderboard(message: types.Message, state: FSMContext) -> None:
    await safe_delete(message)
    await delete_previous_bot_message(message.bot, message.chat.id)
    await _entry(message, message.from_user.id, state)


@router.callback_query(F.data == "menu_leaders", F.message.chat.type == "private")
async def process_leaders_menu(callback: types.CallbackQuery, state: FSMContext) -> None:
    await _entry(callback.message, callback.from_user.id, state)
    await safe_answer(callback)


@router.callback_query(F.data.startswith("leaders_page_"), F.message.chat.type == "private")
async def process_leaders_page(
    callback: types.CallbackQuery, state: FSMContext
) -> None:
    await state.clear()
    raw = callback.data.removeprefix("leaders_page_")
    page = int(raw) if raw.isascii() and raw.isdecimal() else 0
    await _edit_board(callback, page)
    await safe_answer(callback)


@router.callback_query(F.data == "leaders_rename", F.message.chat.type == "private")
async def process_rename_request(callback: types.CallbackQuery, state: FSMContext) -> None:
    await state.set_state(RenameState.waiting_for_name)
    await send_text_menu(callback.message, NICKNAME_PROMPT, get_rename_keyboard())
    await safe_answer(callback)


@router.message(RenameState.waiting_for_name, F.chat.type == "private", F.text)
async def process_rename_save(message: types.Message, state: FSMContext) -> None:
    name = (message.text or "").strip()
    if not NAME_RE.fullmatch(name):
        await safe_delete(message)
        await send_text_menu(
            message, NICKNAME_INVALID, get_nickname_error_keyboard()
        )
        return

    reputation.set_display_name(message.from_user.id, name)
    await state.clear()
    await safe_delete(message)
    await _show(message, message.from_user.id)


@router.callback_query(F.data == "leaders_rules", F.message.chat.type == "private")
async def process_leaders_rules(
    callback: types.CallbackQuery, state: FSMContext
) -> None:
    await state.clear()
    await send_text_menu(callback.message, LEADERS_RULES_TEXT, get_rules_keyboard())
    await safe_answer(callback)


@router.callback_query(F.data == "leaders_hide", F.message.chat.type == "private")
async def process_hide_profile(callback: types.CallbackQuery) -> None:
    reputation.set_public(callback.from_user.id, False)
    await _show(callback.message, callback.from_user.id)
    await safe_answer(callback)


@router.callback_query(F.data == "leaders_consent_yes", F.message.chat.type == "private")
async def process_consent_yes(callback: types.CallbackQuery, state: FSMContext) -> None:
    reputation.set_public(callback.from_user.id, True)
    await state.clear()
    await _show(callback.message, callback.from_user.id)
    await safe_answer(callback)


@router.callback_query(F.data == "leaders_board", F.message.chat.type == "private")
async def process_leaders_board(callback: types.CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await _show(callback.message, callback.from_user.id)
    await safe_answer(callback)
