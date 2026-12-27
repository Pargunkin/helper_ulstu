import json
import sqlite3
import re
from datetime import date
from aiogram.exceptions import TelegramBadRequest
from handlers.logic.common import edit_text_menu
from state import storage
from data.reminders import study as labels
from datetime import timedelta
from secrets import token_hex

from aiogram import F, Router, types
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from data.reminders import texts as t
from handlers.logic.common import send_text_menu
from services import reminders as service, reputation
from services.keyboards import get_reminders_keyboard, get_notification_keyboard
from services import study_reminders as study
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
    if target in t.CALENDAR:
        path = draft.get("date_path", [])
        if path:
            draft["parts"], draft["number"] = path[-1]
            draft["date_path"] = path[:-1]
        elif target == "date":
            draft["parts"] = {}
    elif draft["screen"] in t.CALENDAR:
        draft.pop("date_path", None)
        draft.pop("parts", None)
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
    if (draft["lead"], draft["clock"], enabled) == (
        current["lead"],
        current["clock"],
        current["status"] != "off",
    ):
        return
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
    if not saved:
        return "stale"
    return {"enable": "enabled", "disable": "disabled"}.get(action, "settings")


def calendar_step(draft, screen):
    draft["date_path"] = [
        *draft.get("date_path", []),
        [draft.get("parts", {}), draft.get("number")],
    ]
    go(draft, screen)


def component(draft, kind, n):
    parts = draft.get("parts", {}) | {kind: n}
    if not service.possible(parts):
        return "date"
    missing = next((k for k in ("year", "month", "day") if k not in parts), None)
    if missing is None:
        draft["day"] = date(**parts)
    if missing != draft["screen"]:
        calendar_step(draft, missing or "time")
    draft["parts"] = parts


def enter_date(draft, value):
    full = service.parse_date(value)
    if full:
        draft["day"] = full
        calendar_step(draft, "time")
        return
    for i, (name, form) in enumerate(zip(t.MONTHS, t.GENITIVE), 1):
        if value.casefold() in (name.casefold(), form):
            return component(draft, "month", i)
    if re.fullmatch("[0-9]{4}", value):
        return component(draft, "year", int(value))
    if not re.fullmatch("[0-9]{1,2}", value) or not 1 <= int(value) <= 31:
        return "date"
    n = int(value)
    parts = draft.get("parts", {})
    if n > 12 or draft["screen"] == "day" or "month" in parts and "day" not in parts:
        return component(draft, "day", n)
    if draft["screen"] == "month" or "day" in parts and "month" not in parts:
        return component(draft, "month", n)
    if draft["screen"] != "ambiguous":
        calendar_step(draft, "ambiguous")
    draft["number"] = n


def input_value(draft, value, uid=None, entities=None):
    if uid is not None and require_group(uid, draft):
        return "group"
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
    elif screen in t.CALENDAR:
        return enter_date(draft, value)
    elif screen in ("time", "holiday_time", "summary_time"):
        if not service.valid_clock(value):
            return "clock"
        if screen == "holiday_time":
            draft["clock"] = value
            draft["screen"] = "holidays"
            draft["history"] = draft["history"][:-1]
            return apply_holiday(uid, draft, "clock")
        elif screen == "summary_time":
            if study.settings(uid)["clock"] == value:
                return back(uid, draft)
            study.change(uid, clock=value)
            back(uid, draft)
            return "settings"
        else:
            due = service.timestamp(draft["day"], value)
            if due <= reputation.now().timestamp():
                return "past"
            draft["due"] = due
            go(draft, "preview" if draft["version"] else "repeat")
    else:
        from handlers.logic.study_reminders import receive_value

        return receive_value(uid, draft, value)


def require_group(uid, draft):
    if (
        draft["screen"] in (*labels.KINDS, "summary_time")
        and not study.settings(uid)["group"]
    ):
        reset(draft)
        go(draft, "study")
        return True
    return False


def act(uid, draft, action):
    if require_group(uid, draft):
        return "group"
    if action == "retry":
        return
    if action == "resume":
        saved = service.load_draft(uid)
        if not saved:
            return "stale"
        draft.clear()
        draft.update(saved)
        if require_group(uid, draft):
            return "group"
        return
    if action == "drop":
        with service.transaction() as db:
            removed = service.discard(db, uid, draft["drop_key"])
        return "dropped" if removed else None
    if action == "leave_preview":
        if draft["version"]:
            return open_card(uid, draft, draft["key"], draft["version"])
        reset(draft)
        return
    if action == "add" or action.startswith("edit_"):
        error = service.start_wizard(uid, draft.get("key"), draft.get("version", 0))
        if error:
            return error
        if action != "add":
            go(draft, action[5:])
            return
        reset(draft)
        draft.update(key=token_hex(12), version=0, period=0)
        go(draft, "text")
        return
    if action == "keep":
        go(draft, "preview" if draft["version"] else "date")
        return
    if action == "years":
        draft["year_page"] = 0
        calendar_step(draft, "year")
        return
    if action in ("years_next", "years_prev"):
        draft["year_page"] += 1 if action == "years_next" else -1
        return
    if action in ("as_month", "as_day"):
        return component(draft, action[3:], draft["number"])
    if action[0] in "ymd" and action[1:].isdigit():
        return component(
            draft, {"y": "year", "m": "month", "d": "day"}[action[0]], int(action[1:])
        )
    if action.startswith("s_") or action == "study":
        from handlers.logic.study_reminders import choose

        return choose(uid, draft, action)
    if action == "back":
        return back(uid, draft)
    if action in ("list", "delete", "holiday_time"):
        go(draft, action)
    elif action in ("next", "prev"):
        draft["page"] += 1 if action == "next" else -1
    elif action.startswith("item"):
        return open_card(uid, draft, *draft["keys"][int(action[4:])])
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


def within_function(previous, screen, action):
    if previous == screen:
        return True
    if previous in t.CALENDAR and screen in t.CALENDAR:
        return True
    return action != "back" and (previous, screen) in {
        ("holiday_time", "holidays"),
        ("summary_time", "summary"),
    }


async def show(
    message, state, draft, result=None, previous=None, manual=False, action=None
):
    service.wake()
    was_error = draft.pop("on_error", False)
    if (
        result != "db"
        and draft["screen"] in service.WIZARD
        and not draft.get("version")
        and draft.get("body")
    ):
        try:
            service.remember(message.chat.id, draft)
        except sqlite3.Error:
            result = "db"
    options = {}
    error = result in t.ERRORS or result in labels.ERRORS
    screen = draft["screen"]
    edit = not error and not was_error and within_function(previous, screen, action)
    if error:
        draft["on_error"] = True
    navigation = t.BACK | labels.BACK
    if error:
        text = t.ERROR.format(
            labels.ERRORS.get(result) or service.error_text(result)
        ).strip()
        back_label = t.RETRY.get(screen) or navigation.get(screen, "Назад")
    else:
        text = service.render(message.chat.id, draft, options)
        back_label = navigation[draft["history"][-1]] if draft["history"] else None
    token = token_hex(8)
    keyboard = get_reminders_keyboard(
        draft["screen"],
        token,
        back=back_label,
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
    if edit:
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


async def answer_action(callback, result):
    if result in t.ALERTS:
        await callback.answer(t.ALERTS[result], show_alert=True)
    else:
        await safe_answer(callback)


@router.callback_query(F.message.chat.type == "private", F.data.startswith("rem:"))
async def process(callback: types.CallbackQuery, state: FSMContext):
    uid = callback.from_user.id
    if callback.message.chat.id != uid:
        await safe_answer(callback, t.STALE)
        return
    if callback.data == "rem:demo":
        await safe_answer(
            callback,
            labels.DEMO_NOTICE
            if reputation.is_admin_username(callback.from_user.username)
            else t.STALE,
        )
        return
    if callback.data.startswith(("rem:ask:", "rem:stop:", "rem:leave:")):
        _, action, token = callback.data.split(":", 2)
        try:
            controls = service.notification_action(
                uid, callback.message.message_id, action, token
            )
        except sqlite3.Error:
            await show(callback.message, state, home(), "db")
            await safe_answer(callback)
            return
        if not controls:
            await safe_answer(callback, t.STALE)
            return
        await answer_action(callback, action)
        try:
            await callback.message.edit_reply_markup(
                reply_markup=get_notification_keyboard(*controls)
            )
        except TelegramBadRequest as exc:
            if (
                "message is not modified" not in exc.message.lower()
                and "message to edit not found" not in exc.message.lower()
            ):
                raise
        return
    draft = await state.get_data()
    if (
        await state.get_state() != Reminders.active.state
        or callback.data not in draft.get("allowed", ())
    ):
        await safe_answer(
            callback, None if callback.data.endswith(":drop") else t.STALE
        )
        return
    action = callback.data.split(":")[-1]
    previous = draft["screen"]
    try:
        result = act(callback.from_user.id, draft, action)
    except sqlite3.Error:
        draft = await state.get_data()
        result = "db"
    try:
        await show(
            callback.message, state, draft, result, previous=previous, action=action
        )
    finally:
        await answer_action(callback, result)


@router.message(Command("test_reminders"), F.chat.type == "private")
async def preview_notification(message: types.Message, command: CommandObject):
    if (
        not message.from_user
        or message.from_user.id != message.chat.id
        or not reputation.is_admin_username(message.from_user.username)
    ):
        return
    kind = {"pairs": "pairs", "schedule": "summary"}.get((command.args or "").strip())
    if kind:
        await message.answer(
            study.preview_alert(kind),
            reply_markup=get_notification_keyboard(kind, demo=True),
            disable_web_page_preview=True,
        )


@router.message(Reminders.active, F.chat.type == "private", ~F.text.startswith("/"))
async def receive(message: types.Message, state: FSMContext):
    draft = await state.get_data()
    if not draft.get("screen") or message.chat.id != message.from_user.id:
        return
    previous = draft["screen"]
    try:
        result = input_value(
            draft, message.text or "", message.from_user.id, message.entities
        )
    except sqlite3.Error:
        draft = await state.get_data()
        result = "db"
    await safe_delete(message)
    await show(message, state, draft, result, previous=previous, manual=True)
