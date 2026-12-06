"""Экран «Лидеры»: согласие на публичность и страницы топа."""

from aiogram import F, Router, types
from aiogram.filters import Command

from data.leaders.texts import (
    CONSENT_TEXT,
    LEADERS_EMPTY,
    LEADERS_HEADER,
    LEADERS_NO_PLACE,
    LEADERS_PAGE,
    LEADERS_ROW,
    LEADERS_RULES_TEXT,
    LEADERS_SELF,
    LEADERS_SELF_HIDDEN,
)
from handlers.logic.common import send_text_menu
from services import reputation
from services.keyboards import (
    get_consent_keyboard,
    get_leaders_keyboard,
    get_rules_keyboard,
)
from services.utils import delete_previous_bot_message, safe_answer, safe_delete

router = Router()

PER_PAGE = 10


def _name_of(row: dict) -> str:
    if row["is_public"] and row["username"]:
        return f"@{row['username']}"
    return row["display_name"] or "Аноним"


def _board_text(page: int, user_id: int) -> tuple[str, object, int]:
    total = reputation.ranked_count()
    total_pages = max(1, (total + PER_PAGE - 1) // PER_PAGE)
    page = max(0, min(page, total_pages - 1))

    rows = reputation.top(PER_PAGE, page * PER_PAGE)
    if rows:
        lines = [LEADERS_HEADER]
        for number, row in enumerate(rows, start=page * PER_PAGE + 1):
            lines.append(
                LEADERS_ROW.format(
                    place=number,
                    name=_name_of(row),
                    points=row["points"],
                    streak=row["streak"],
                )
            )
        text = "\n".join(lines)
        if total_pages > 1:
            text += "\n\n" + LEADERS_PAGE.format(page=page + 1, total=total_pages)
    else:
        text = LEADERS_EMPTY

    me = reputation.get(user_id)
    if me and me["points"] > 0:
        template = LEADERS_SELF if me["is_public"] else LEADERS_SELF_HIDDEN
        text += template.format(
            place=reputation.rank(user_id),
            points=me["points"],
            streak=me["streak"],
        )
    else:
        text += LEADERS_NO_PLACE

    return text, get_leaders_keyboard(page, total_pages), page


async def _show(message: types.Message, user_id: int, page: int = 0) -> None:
    text, keyboard, _ = _board_text(page, user_id)
    await send_text_menu(message, text, keyboard)


async def _entry(message: types.Message, user_id: int) -> None:
    if not reputation.consent_decided(user_id):
        await send_text_menu(message, CONSENT_TEXT, get_consent_keyboard())
        return
    await _show(message, user_id)


@router.message(Command("leaderboard"), F.chat.type == "private")
async def cmd_leaderboard(message: types.Message) -> None:
    await safe_delete(message)
    await delete_previous_bot_message(message.bot, message.chat.id)
    await _entry(message, message.from_user.id)


@router.callback_query(F.data == "menu_leaders", F.message.chat.type == "private")
async def process_leaders_menu(callback: types.CallbackQuery) -> None:
    await _entry(callback.message, callback.from_user.id)
    await safe_answer(callback)


@router.callback_query(F.data.startswith("leaders_page_"), F.message.chat.type == "private")
async def process_leaders_page(callback: types.CallbackQuery) -> None:
    raw = callback.data.removeprefix("leaders_page_")
    page = int(raw) if raw.isdigit() else 0
    await _show(callback.message, callback.from_user.id, page)
    await safe_answer(callback)


@router.callback_query(F.data == "leaders_rules", F.message.chat.type == "private")
async def process_leaders_rules(callback: types.CallbackQuery) -> None:
    await send_text_menu(callback.message, LEADERS_RULES_TEXT, get_rules_keyboard())
    await safe_answer(callback)


@router.callback_query(F.data == "leaders_consent_yes", F.message.chat.type == "private")
async def process_consent_yes(callback: types.CallbackQuery) -> None:
    reputation.set_public(callback.from_user.id, True)
    await _show(callback.message, callback.from_user.id)
    await safe_answer(callback)


@router.callback_query(F.data == "leaders_consent_no", F.message.chat.type == "private")
async def process_consent_no(callback: types.CallbackQuery) -> None:
    reputation.set_public(callback.from_user.id, False)
    await _show(callback.message, callback.from_user.id)
    await safe_answer(callback)
