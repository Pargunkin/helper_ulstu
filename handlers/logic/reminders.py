from datetime import timedelta
from secrets import token_hex

from aiogram import F, Router, types
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from data.reminders import texts as t
from handlers.logic.common import send_text_menu
from services import reminders as service, reputation
from services.keyboards import get_reminders_keyboard
from services.utils import safe_answer, safe_delete

router = Router()


class Reminders(StatesGroup):
    active = State()


def home():
    return dict(screen="home", history=[], page=0)


def go(draft, screen):
    draft["history"] = [*draft["history"], draft["screen"]]
    draft["screen"] = screen


def reset(draft, screen="home"):
    page = draft.get("page", 0)
    draft.clear()
    draft.update(home())
    if screen == "list":
        draft["page"] = page
        go(draft, "list")


def open_card(uid, draft, key, version):
    item = service.personal(uid, key)
    reset(draft, "list")
    if not item or item["version"] != version or item["status"] != "active":
        return "stale"
    draft.update(
        key=key,
        version=version,
        body=item["body"],
        period=item["period"],
        due=item["due"],
        day=service.local(item["due"]).date(),
    )
    go(draft, "card")


def back(uid, draft):
    target = draft["history"][-1]
    if target == "card":
        return open_card(uid, draft, draft["key"], draft["version"])
    if target in ("home", "list"):
        reset(draft, target)
    else:
        draft["screen"] = target
        draft["history"] = draft["history"][:-1]


def input_value(draft, value):
    screen = draft["screen"]
    value = value.strip()
    if screen == "text":
        if not 0 < len(value) <= service.MAX_TEXT:
            return "invalid"
        draft["body"] = value
        go(draft, "preview" if draft["version"] else "date")
    elif screen == "date":
        day = service.parse_date(value)
        if not day:
            return "date"
        draft["day"] = day
        go(draft, "time")
    elif screen in ("time", "holiday_time"):
        if not service.valid_clock(value):
            return "clock"
        if screen == "holiday_time":
            draft["clock"] = value
            draft["screen"] = "holidays"
            draft["history"] = draft["history"][:-1]
        else:
            due = service.timestamp(draft["day"], value)
            if due <= reputation.now().timestamp():
                return "past"
            draft["due"] = due
            go(draft, "preview" if draft["version"] else "repeat")
    else:
        return "buttons"


def act(uid, draft, action):
    if action == "back":
        return back(uid, draft)
    if action == "cancel":
        if draft["screen"] == "holiday_time":
            return back(uid, draft)
        if draft["version"]:
            return open_card(uid, draft, draft["key"], draft["version"]) or "cancelled"
        reset(draft, "list" if "list" in draft["history"] else "home")
        return "cancelled"
    if action == "add":
        if len(service.personal(uid)) >= service.MAX_ACTIVE:
            return "limit"
        draft.update(key=token_hex(12), version=0, period=0)
        go(draft, "text")
    elif action in ("list", "delete", "holiday_time"):
        go(draft, action)
    elif action in ("next", "prev"):
        draft["page"] += 1 if action == "next" else -1
    elif action.startswith("item"):
        return open_card(uid, draft, *draft["keys"][int(action[4:])])
    elif action.startswith("edit_"):
        go(draft, action[5:])
    elif action in ("today", "tomorrow"):
        day = reputation.now().date() + timedelta(days=int(action == "tomorrow"))
        return input_value(draft, day.strftime("%d.%m.%Y"))
    elif action.startswith("hour"):
        return input_value(draft, f"{int(action[4:]):02}:00")
    elif action.startswith("period"):
        draft["period"] = int(action[6:])
        go(draft, "preview")
    elif action == "save":
        result = service.save(
            uid,
            draft["key"],
            draft["body"],
            draft["due"],
            draft["period"],
            draft["version"],
        )
        if result == "past":
            if "time" in draft["history"]:
                draft["history"] = draft["history"][: draft["history"].index("time")]
                draft["screen"] = "time"
            else:
                draft["history"] = ["home", "list", "card", "date"]
                draft["screen"] = "time"
        else:
            reset(draft, "list")
        return result
    elif action == "confirm":
        removed = service.remove(uid, draft["key"], draft["version"])
        reset(draft, "list")
        return "deleted" if removed else "stale"
    elif action == "holidays":
        current = service.settings(uid)
        draft.update(
            lead=current["lead"], clock=current["clock"], version=current["version"]
        )
        go(draft, "holidays")
    elif action.startswith("lead"):
        draft["lead"] = int(action[4:])
    elif action in ("enable", "disable"):
        enabled = service.settings(uid)["status"] != "off"
        event = draft["event"] if action == "enable" else None
        saved = service.configure(
            uid, draft["lead"], draft["clock"], draft["version"], event
        )
        reset(draft)
        if not saved:
            act(uid, draft, "holidays")
            return "stale"
        return ("changed" if enabled else "enabled") if event else "disabled"


async def show(message, state, draft, result=None):
    options = {}
    text = service.render(message.chat.id, draft, options)
    error = result in t.ERRORS
    if result:
        notice = service.error_text(result) if error else t.CONFIRM[result]
        text = notice + "\n\n" + text
    token = token_hex(8)
    keyboard = get_reminders_keyboard(
        draft["screen"],
        token,
        back=t.BACK[draft["history"][-1]] if draft["history"] else None,
        error=error,
        **options,
    )
    draft["allowed"] = [
        b.callback_data
        for row in keyboard.inline_keyboard
        for b in row
        if b.callback_data.startswith("rem:")
    ]
    await state.set_state(Reminders.active)
    await state.set_data(draft)
    await send_text_menu(message, text, keyboard)


@router.callback_query(F.message.chat.type == "private", F.data == "tool_reminders")
async def start(callback: types.CallbackQuery, state: FSMContext):
    if callback.message.chat.id != callback.from_user.id:
        await safe_answer(callback, t.STALE)
        return
    await state.clear()
    await show(callback.message, state, home())
    await safe_answer(callback)


@router.callback_query(F.message.chat.type == "private", F.data.startswith("rem:"))
async def process(callback: types.CallbackQuery, state: FSMContext):
    draft = await state.get_data()
    if (
        callback.message.chat.id != callback.from_user.id
        or await state.get_state() != Reminders.active.state
        or callback.data not in draft.get("allowed", ())
    ):
        await safe_answer(callback, t.STALE)
        return
    result = act(callback.from_user.id, draft, callback.data.split(":")[-1])
    await show(callback.message, state, draft, result)
    await safe_answer(callback)


@router.message(Reminders.active, F.chat.type == "private", ~F.text.startswith("/"))
async def receive(message: types.Message, state: FSMContext):
    draft = await state.get_data()
    if not draft.get("screen") or message.chat.id != message.from_user.id:
        return
    result = input_value(draft, message.text or "")
    await show(message, state, draft, result)
    await safe_delete(message)
