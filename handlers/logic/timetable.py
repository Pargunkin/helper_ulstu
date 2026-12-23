from datetime import date

from aiogram import F, Router, types
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from data import timetable as texts
from handlers.logic.common import send_text_menu
from services.keyboards import PairsAction, get_back_menu, get_pairs_day, get_pairs_search
from services.reputation import now
from services.timetable import day_text, search, search_text
from services.timetable_client import timetable
from services.utils import safe_answer, safe_delete

router = Router()


class PairsState(StatesGroup):
    searching = State()
    viewing = State()


async def _error(message: types.Message, state: FSMContext, text: str) -> None:
    await state.clear()
    await send_text_menu(message, text, get_back_menu())


async def _results(message: types.Message, state: FSMContext, kind: str, query: str, page: int) -> None:
    if not timetable.snapshot:
        text = texts.UNAVAILABLE if timetable.failed else texts.LOADING
        await _error(message, state, text)
        return
    matches = search(kind, query)
    if not matches:
        await _error(message, state, texts.NO_MATCH)
        return
    if not 0 <= page * texts.PAGE_SIZE < len(matches):
        await _error(message, state, texts.EXPIRED)
        return
    start = page * texts.PAGE_SIZE
    await state.set_state(PairsState.searching)
    await state.set_data({"kind": kind, "query": query, "start": start,
                          "choices": matches[start:start + texts.PAGE_SIZE]})
    await send_text_menu(message, search_text(kind, page, len(matches)), get_pairs_search(kind, matches, page))


@router.message(PairsState.searching, F.chat.type == "private")
async def process_pairs_query(message: types.Message, state: FSMContext) -> None:
    data = await state.get_data()
    await safe_delete(message)
    if not message.text or not message.text.strip():
        await _error(message, state, texts.NO_MATCH)
        return
    await _results(message, state, data["kind"], message.text.strip(), 0)


@router.callback_query(PairsAction.filter(), F.message.chat.type == "private")
async def process_pairs_action(callback: types.CallbackQuery, callback_data: PairsAction, state: FSMContext) -> None:
    await safe_answer(callback)
    message = callback.message
    action, index = callback_data.action, callback_data.index
    if action in {"group", "teacher"}:
        await state.clear()
        await _results(message, state, action, "", 0)
        return
    data = await state.get_data()
    if await state.get_state() not in {PairsState.searching.state, PairsState.viewing.state}:
        await _error(message, state, texts.EXPIRED)
        return
    if action == "page":
        await _results(message, state, data["kind"], data["query"], index)
        return
    offset = index - data["start"]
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
    today = now().date()
    try:
        day = date.fromisoformat(callback_data.day) if callback_data.day else today
        if abs((day - today).days) > 730:
            raise ValueError
    except ValueError:
        await _error(message, state, texts.EXPIRED)
        return
    await state.set_state(PairsState.viewing)
    await send_text_menu(message, day_text(label, data["kind"], days, day), get_pairs_day(index, day, days))
