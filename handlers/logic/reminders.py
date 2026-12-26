import json
from datetime import date
from aiogram.exceptions import TelegramBadRequest
from handlers.logic.common import edit_text_menu
from state import storage
from data.reminders import study as labels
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
        entities=item["entities"],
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


def apply_holiday(uid, draft, action):
    current = service.settings(uid)
    if action != "clock":
        draft["clock"] = current["clock"]
    if not action.startswith("lead"):
        draft["lead"] = current["lead"]
    enabled = action == "enable" or (action != "disable" and current["status"] != "off")
    event = (
        service.upcoming(uid, draft["lead"], draft["clock"], reputation.now())
        if enabled
        else None
    )
    saved = service.configure(
        uid, draft["lead"], draft["clock"], current["version"], event
    )
    current = service.settings(uid)
    draft.update(
        lead=current["lead"], clock=current["clock"], version=current["version"]
    )
    return None if saved else "stale"


def input_value(draft, value, uid=None, entities=None):
    screen = draft["screen"]
    if screen != "text":
        value = value.strip()
    if screen == "text":
        if not value.strip() or not 0 < len(value) <= service.MAX_TEXT:
            return "invalid"
        draft["body"] = value
        draft["entities"] = json.dumps(
            [
                e.model_dump(
                    mode="json",
                    exclude_none=True,
                    include={
                        "type",
                        "offset",
                        "length",
                        "url",
                        "language",
                        "custom_emoji_id",
                    },
                )
                for e in entities or ()
            ],
            ensure_ascii=False,
        )
        go(draft, "preview" if draft["version"] else "date")
    elif screen in ("date", "year", "month", "day"):
        day = service.parse_date(value)
        if not day:
            return "date"
        draft["day"] = day
        go(draft, "time")
    elif screen in ("time", "holiday_time", "summary_time"):
        if not service.valid_clock(value):
            return "clock"
        if screen == "holiday_time":
            draft["clock"] = value
            draft["screen"] = "holidays"
            draft["history"] = draft["history"][:-1]
            return apply_holiday(uid, draft, "clock")
        elif screen == "summary_time":
            from services import study_reminders as study

            study.change(uid, clock=value)
            return back(uid, draft)
        else:
            due = service.timestamp(draft["day"], value)
            if due <= reputation.now().timestamp():
                return "past"
            draft["due"] = due
            go(
                draft,
                "deadline_lead"
                if draft.get("deadline")
                else "preview"
                if draft["version"]
                else "repeat",
            )
    else:
        from handlers.logic.study_reminders import receive_value

        return receive_value(uid, draft, value)


def act(uid, draft, action):
    if action == "resume":
        saved = service.load_draft(uid)
        if not saved:
            return "stale"
        draft.clear()
        draft.update(saved)
        return
    if action == "drop":
        saved = service.load_draft(uid)
        if not saved:
            return "stale"
        draft["drop_key"] = saved["key"]
        go(draft, "drop")
        return
    if action == "discard":
        with service.transaction() as db:
            service.discard(db, uid, draft["drop_key"])
        back(uid, draft)
        return "discarded"
    if action in ("add", "s_new") or action.startswith("edit_"):
        if service.load_draft(uid):
            return "draft"
    if action == "keep":
        go(draft, "preview" if draft["version"] else "date")
        return
    if action == "years":
        draft["year_page"] = 0
        go(draft, "year")
        return
    if action in ("years_next", "years_prev"):
        draft["year_page"] += 1 if action == "years_next" else -1
        return
    if action[0] in "ymd" and action[1:].isdigit():
        n = int(action[1:])
        if action[0] == "d":
            return input_value(
                draft, date(draft["year"], draft["month"], n).strftime("%d.%m.%Y")
            )
        if action[0] == "y":
            draft["year"] = n
            go(draft, "month")
        else:
            draft["month"] = n
            go(draft, "day")
        return
    if action.startswith("s_") or action == "study":
        from handlers.logic.study_reminders import choose

        return choose(uid, draft, action)
    if action == "back":
        return back(uid, draft)
    if action == "cancel":
        if draft["screen"] in ("holiday_time", "summary_time"):
            return back(uid, draft)
        if draft["screen"] == "delete":
            return back(uid, draft)
        if draft.get("deadline") or draft["version"]:
            reset(draft)
            return "paused"
        reset(draft, "list" if "list" in draft["history"] else "home")
        return "paused"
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
    elif action == "current":
        return input_value(
            draft,
            service.when(draft["due"]).split()[-1]
            if draft["screen"] == "time"
            else draft["clock"],
            uid,
        )
    elif action.startswith("hour"):
        return input_value(draft, f"{int(action[4:]):02}:00", uid)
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
            draft["entities"],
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
        return apply_holiday(uid, draft, action)
    elif action in ("enable", "disable"):
        return apply_holiday(uid, draft, action)


async def show(message, state, draft, result=None, edit=False, manual=False):
    service.wake()
    if draft["screen"] in service.WIZARD:
        service.remember(message.chat.id, draft)
    options = {}
    text = service.render(message.chat.id, draft, options)
    error = result in t.ERRORS or result in labels.ERRORS
    if result:
        if error:
            text = (
                t.ERROR.format(labels.ERRORS.get(result) or service.error_text(result))
                + text
            )
        else:
            text = (
                t.OK + (labels.CONFIRM.get(result) or t.CONFIRM[result]) + "\n\n" + text
            )
    token = token_hex(8)
    keyboard = get_reminders_keyboard(
        draft["screen"],
        token,
        back=(t.BACK | labels.BACK)[draft["history"][-1]] if draft["history"] else None,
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
    if edit and not error:
        if manual:
            previous = storage.last_messages.get(message.chat.id)
            if isinstance(previous, int):
                message = message.model_copy(update={"message_id": previous}).as_(
                    message.bot
                )
            else:
                edit = False
        if edit:
            try:
                await edit_text_menu(message, text, keyboard)
                return
            except TelegramBadRequest as exc:
                if "message to edit not found" not in str(exc).lower():
                    raise
    try:
        await send_text_menu(message, text, keyboard)
    except TelegramBadRequest as exc:
        if (
            not service.invalid_markup(exc)
            or not draft.get("entities")
            or draft["entities"] == "[]"
        ):
            raise
        fallback = service.render(message.chat.id, dict(draft, entities="[]"), {})
        await send_text_menu(message, fallback, keyboard)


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
    await show(
        callback.message,
        state,
        draft,
        result,
        edit=draft["screen"]
        in (
            "holidays",
            "holiday_time",
            "study",
            "summary",
            "pairs",
            "changes",
            "deadlines",
            "summary_time",
        ),
    )
    await safe_answer(callback)


@router.message(Reminders.active, F.chat.type == "private", ~F.text.startswith("/"))
async def receive(message: types.Message, state: FSMContext):
    draft = await state.get_data()
    if not draft.get("screen") or message.chat.id != message.from_user.id:
        return
    result = input_value(
        draft, message.text or "", message.from_user.id, message.entities
    )
    await show(
        message,
        state,
        draft,
        result,
        edit=draft["screen"] in ("holidays", "summary"),
        manual=True,
    )
    await safe_delete(message)
