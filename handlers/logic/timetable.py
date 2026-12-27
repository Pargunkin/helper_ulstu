import logging
from datetime import date

from aiogram import F, Router, types
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from data import timetable as texts
from handlers.logic.common import edit_text_menu, send_text_menu
from services.keyboards import (
    PairsAction,
    get_pairs_day,
    get_pairs_group_keyboard,
    get_pairs_menu,
    get_pairs_no_match_keyboard,
    get_pairs_search,
    get_pairs_search_back_keyboard,
)
from services import reputation
from services.reputation import now
from services.timetable import (
    day_text,
    format_group_name,
    no_match_text,
    prompt_text,
    resolve_teacher_link,
    results_text,
    search,
)
from services.timetable_client import timetable
from services.utils import safe_answer, safe_delete
from state import storage as app_state

router = Router()


class PairsState(StatesGroup):
    searching = State()
    viewing = State()


def _favorite(chat_id: int) -> str | None:
    value = app_state.favorite_groups.get(chat_id)
    return value if isinstance(value, str) and value else None


def _parse_day(raw: str) -> date | None:
    today = now().date()
    try:
        day = date.fromisoformat(raw) if raw else today
        if abs((day - today).days) > 730:
            raise ValueError
        return day
    except ValueError:
        return None


async def _error(message: types.Message, state: FSMContext, text: str, keyboard=None) -> None:
    if (await state.get_data()).get("other_groups"):
        await state.set_state(PairsState.searching)
        await state.set_data({"kind": "group", "pick_favorite": False, "other_groups": True})
        keyboard = get_pairs_group_keyboard(other_groups=True)
    else:
        await state.clear()
    await send_text_menu(message, text, keyboard or get_pairs_search_back_keyboard())


async def _results(
    message: types.Message,
    state: FSMContext,
    kind: str,
    query: str,
    page: int,
    pick_favorite: bool = False,
    return_token: str | None = None,
) -> None:
    if not timetable.snapshot:
        text = texts.UNAVAILABLE if timetable.failed else texts.LOADING
        await _error(message, state, text)
        return
    matches = search(kind, query)
    if not matches:
        await _error(message, state, no_match_text(kind, query), get_pairs_no_match_keyboard(kind))
        return
    if not 0 <= page * texts.PAGE_SIZE < len(matches):
        await _error(message, state, texts.EXPIRED)
        return
    other_groups = kind == "group" and bool((await state.get_data()).get("other_groups"))
    start = page * texts.PAGE_SIZE
    await state.set_state(PairsState.searching)
    await state.set_data({
        "kind": kind,
        "query": query,
        "start": start,
        "choices": matches[start:start + texts.PAGE_SIZE],
        "pick_favorite": pick_favorite and not other_groups,
        "other_groups": other_groups,
        "return_token": return_token,
    })
    await send_text_menu(
        message,
        results_text(kind, query, page, len(matches)),
        get_pairs_search(kind, matches, page, query, return_token, other_groups),
    )


@router.message(PairsState.searching, F.chat.type == "private")
async def process_pairs_query(message: types.Message, state: FSMContext) -> None:
    data = await state.get_data()
    await safe_delete(message)
    if not message.text or not message.text.strip():
        kind = data["kind"]
        await _error(message, state, no_match_text(kind, ""), get_pairs_no_match_keyboard(kind))
        return
    await _results(
        message,
        state,
        data["kind"],
        message.text.strip(),
        0,
        data.get("pick_favorite", False),
    )


@router.callback_query(PairsAction.filter(), F.message.chat.type == "private")
async def process_pairs_action(callback: types.CallbackQuery, callback_data: PairsAction, state: FSMContext) -> None:
    message = callback.message
    chat_id = message.chat.id
    action, index = callback_data.action, callback_data.index
    answered = False

    async def respond(text: str | None = None) -> None:
        nonlocal answered
        if answered:
            return
        answered = True
        await safe_answer(callback, text)

    try:
        if action not in {"day", "unfavorite"}:
            await respond()
        if action in {"favorite", "unfavorite"} and (await state.get_data()).get("other_groups"):
            return
        if action == "return_group":
            link = resolve_teacher_link(callback_data.day)
            if link is None:
                await _error(message, state, texts.EXPIRED)
                return
            if not timetable.snapshot:
                text = texts.UNAVAILABLE if timetable.failed else texts.LOADING
                await _error(message, state, text)
                return
            group = link["group"]
            label = format_group_name(group)
            days = await timetable.schedule(group)
            if days is None:
                await _error(message, state, texts.UNAVAILABLE)
                return
            day = _parse_day(link["day"])
            if day is None:
                await _error(message, state, texts.EXPIRED)
                return
            favorite = _favorite(chat_id)
            other_groups = bool(favorite and favorite != group)
            await state.set_state(PairsState.searching if other_groups else PairsState.viewing)
            await state.set_data({
                "other_groups": other_groups,
                "kind": "group",
                "query": label,
                "start": 0,
                "choices": [(group, label)],
                "pick_favorite": False,
            })
            await send_text_menu(
                message,
                day_text(label, "group", days, day, group_key=group),
                get_pairs_day(
                    0,
                    day,
                    days,
                    favorite=favorite == group,
                    other_groups=other_groups,
                    kind="group",
                ),
            )
            return
        if action in {"teacher", "search_teacher"}:
            await state.set_state(PairsState.searching)
            await state.set_data({"kind": "teacher", "pick_favorite": False})
            await send_text_menu(message, prompt_text("teacher"), get_pairs_search_back_keyboard())
            return
        if action == "search_group":
            other_groups = bool(_favorite(chat_id))
            await state.set_state(PairsState.searching)
            await state.set_data({"kind": "group", "pick_favorite": False, "other_groups": other_groups})
            await send_text_menu(message, prompt_text("group", other_groups), get_pairs_group_keyboard(other_groups))
            return
        if action == "favorite":
            await state.set_state(PairsState.searching)
            await state.set_data({"kind": "group", "pick_favorite": True})
            await send_text_menu(message, texts.FAVORITE_PROMPT, get_pairs_search_back_keyboard())
            return
        if action == "group":
            favorite = _favorite(chat_id)
            if favorite:
                if not timetable.snapshot:
                    text = texts.UNAVAILABLE if timetable.failed else texts.LOADING
                    await _error(message, state, text)
                    return
                if favorite in timetable.snapshot["groups"]:
                    days = await timetable.schedule(favorite)
                    if days is None:
                        await _error(message, state, texts.UNAVAILABLE)
                        return
                    today = now().date()
                    label = format_group_name(favorite)
                    await state.set_state(PairsState.viewing)
                    await state.set_data({
                        "kind": "group",
                        "query": label,
                        "start": 0,
                        "choices": [(favorite, label)],
                        "pick_favorite": False,
                    })
                    await send_text_menu(
                        message,
                        day_text(label, "group", days, today, group_key=favorite),
                        get_pairs_day(0, today, days, favorite=True),
                    )
                    return
                if (await state.get_data()).get("other_groups"):
                    await _error(message, state, texts.UNAVAILABLE)
                    return
                app_state.favorite_groups.pop(chat_id, None)
            await state.set_state(PairsState.searching)
            await state.set_data({"kind": "group", "pick_favorite": False})
            await send_text_menu(message, prompt_text("group"), get_pairs_group_keyboard())
            return
        data = await state.get_data()
        if await state.get_state() not in {PairsState.searching.state, PairsState.viewing.state}:
            await _error(message, state, texts.EXPIRED)
            return
        if not {"kind", "query", "start", "choices"} <= data.keys():
            await _error(message, state, texts.EXPIRED)
            return
        if action == "page":
            await _results(
                message,
                state,
                data["kind"],
                data["query"],
                index,
                data.get("pick_favorite", False),
                data.get("return_token"),
            )
            return
        offset = index - data["start"]
        if action == "unfavorite":
            if not 0 <= offset < len(data["choices"]) or data["choices"][offset][0] != _favorite(chat_id):
                await _error(message, state, texts.EXPIRED)
                return
            _, label = data["choices"][offset]
            app_state.favorite_groups.pop(chat_id, None)
            await respond(texts.FAVORITE_REMOVED.format(name=label))
            await state.clear()
            await send_text_menu(message, texts.PAIRS_MENU, get_pairs_menu())
            return
        if action != "day" or not 0 <= offset < len(data["choices"]):
            await _error(message, state, texts.EXPIRED)
            return
        name, label = data["choices"][offset]
        days = await timetable.schedule(name)
        if await state.get_data() != data:
            return
        if days is None:
            await _error(message, state, texts.UNAVAILABLE)
            return
        day = _parse_day(callback_data.day)
        if day is None:
            await _error(message, state, texts.EXPIRED)
            return
        picking = bool(data.get("pick_favorite") and data["kind"] == "group")
        if picking:
            app_state.favorite_groups[chat_id] = name
            data["pick_favorite"] = False
            await state.set_data(data)
            try:
                reputation.award_timetable_favorite(callback.from_user.id)
            except Exception:
                logging.exception("Не удалось начислить очки за избранную группу")
        try:
            reputation.award_timetable_search(
                callback.from_user.id, data["kind"], name
            )
        except Exception:
            logging.exception("Не удалось начислить очки за расписание")
        await respond(texts.FAVORITE_ADDED.format(name=label) if picking else None)
        other_groups = data.get("other_groups", False)
        await state.set_state(PairsState.searching if other_groups else PairsState.viewing)
        text = day_text(
            label,
            data["kind"],
            days,
            day,
            group_key=name if data["kind"] == "group" else None,
        )
        keyboard = get_pairs_day(
            index,
            day,
            days,
            favorite=data["kind"] == "group" and _favorite(chat_id) == name,
            kind=data["kind"],
            return_token=data.get("return_token"),
            other_groups=other_groups,
        )
        if callback_data.day:
            await edit_text_menu(message, text, keyboard)
        else:
            await send_text_menu(message, text, keyboard)
    finally:
        await respond()


async def open_teacher_link(
    message: types.Message,
    state: FSMContext,
    token: str,
    link: dict,
) -> None:
    if not timetable.snapshot:
        text = texts.UNAVAILABLE if timetable.failed else texts.LOADING
        await _error(message, state, text)
        return
    query = link.get("teacher", "")
    matches = search("teacher", query)
    if not matches:
        await _error(
            message,
            state,
            no_match_text("teacher", query),
            get_pairs_no_match_keyboard("teacher"),
        )
        return
    if len(matches) > 1:
        await _results(message, state, "teacher", query, 0, False, token)
        return
    name, label = matches[0]
    days = await timetable.schedule(name)
    if days is None:
        await _error(message, state, texts.UNAVAILABLE)
        return
    day = _parse_day(link.get("day", ""))
    if day is None:
        day = now().date()
    await state.set_state(PairsState.viewing)
    await state.set_data({
        "kind": "teacher",
        "query": label,
        "start": 0,
        "choices": [(name, label)],
        "pick_favorite": False,
        "return_token": token,
    })
    await send_text_menu(
        message,
        day_text(label, "teacher", days, day),
        get_pairs_day(
            0,
            day,
            days,
            favorite=False,
            kind="teacher",
            return_token=token,
        ),
    )
