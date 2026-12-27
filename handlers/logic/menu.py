from aiogram import F, Router, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext

from data.emoji import ICON_STUDENT, ICON_TOOLS
from data.weather.texts import TOOL_WEATHER_TEXT
from data.teachers.texts import TEACHER_TOOL_TEXT
from data.timetable.texts import PAIRS_MENU
from data.menu import (
    STUB_FALLBACK_TEXT,
    DOCS_MENU_TEXT,
    FAQ_MENU_TEXT,
    MAIN_MENU_TEXT,
    NAVIGATION_MENU_TEXT,
    RESOURCES_MENU_TEXT,
    SAVE_UNAVAILABLE,
    STUDENT_MENU_TEXT,
    TOOLS_MENU_TEXT,
)
from handlers.logic.stubs import STUB_TEXTS
from handlers.logic.common import send_main_menu, send_text_menu
from services import reputation
from services.media import send_cached_photo, send_cached_video
from system import config
from services.keyboards import (
    get_back_keyboard,
    get_back_menu,
    get_docs_pass_keyboard,
    get_docs_pass_branch_keyboard,
    get_site_keyboard,
    get_site_branch_keyboard,
    get_weather_keyboard,
    get_pairs_menu,
    get_docs_item_keyboard,
    get_docs_sport_keyboard,
    get_sport_keyboard,
    get_resources_item_keyboard,
    get_docs_menu,
    get_faq_menu,
    get_navigation_menu,
    get_resources_menu,
    get_student_menu,
    get_tools_menu,
)
from services.utils import safe_answer, safe_delete

router = Router()


@router.message(Command("start"), F.chat.type == "private")
async def cmd_start(message: types.Message, state: FSMContext) -> None:
    parts = (message.text or "").split(maxsplit=1)
    payload = parts[1].strip() if len(parts) > 1 else ""
    await state.clear()
    await safe_delete(message)
    if payload.startswith("tr_"):
        from handlers.logic.timetable import open_teacher_link
        from services.timetable import resolve_teacher_link

        token = payload[3:]
        link = resolve_teacher_link(token)
        if link is not None:
            await open_teacher_link(message, state, token, link)
            return
    await send_main_menu(message, MAIN_MENU_TEXT)


@router.message(Command("save"), F.chat.type == "private")
async def cmd_save(message: types.Message, state: FSMContext) -> None:
    await state.clear()
    await safe_delete(message)
    user = message.from_user
    if user is None or not reputation.can_save(user.id, user.username):
        await send_text_menu(message, SAVE_UNAVAILABLE, get_back_menu())
        return
    await send_main_menu(message, MAIN_MENU_TEXT, keep_previous=True)


@router.callback_query(F.data == "menu_student", F.message.chat.type == "private")
async def process_student(callback: types.CallbackQuery) -> None:
    await send_text_menu(
        callback.message,
        STUDENT_MENU_TEXT,
        get_student_menu(),
    )
    await safe_answer(callback)


@router.callback_query(F.data == "menu_tools", F.message.chat.type == "private")
async def process_tools(callback: types.CallbackQuery) -> None:
    await send_text_menu(callback.message, TOOLS_MENU_TEXT, get_tools_menu())
    await safe_answer(callback)


@router.callback_query(F.data == "menu_docs", F.message.chat.type == "private")
async def process_docs(callback: types.CallbackQuery) -> None:
    await send_text_menu(
        callback.message,
        DOCS_MENU_TEXT,
        get_docs_menu(),
    )
    await safe_answer(callback)


@router.callback_query(F.data == "menu_faq", F.message.chat.type == "private")
async def process_faq(callback: types.CallbackQuery) -> None:
    await send_text_menu(
        callback.message,
        FAQ_MENU_TEXT,
        get_faq_menu(),
    )
    await safe_answer(callback)


@router.callback_query(F.data == "menu_navigation", F.message.chat.type == "private")
async def process_navigation(callback: types.CallbackQuery) -> None:
    await send_text_menu(
        callback.message,
        NAVIGATION_MENU_TEXT,
        get_navigation_menu(),
    )
    await safe_answer(callback)


@router.callback_query(F.data == "menu_resources", F.message.chat.type == "private")
async def process_resources(callback: types.CallbackQuery) -> None:
    await send_text_menu(
        callback.message,
        RESOURCES_MENU_TEXT,
        get_resources_menu(),
        disable_web_page_preview=True,
    )
    await safe_answer(callback)


@router.callback_query(F.data == "tool_quote", F.message.chat.type == "private")
async def process_tool_quote(callback: types.CallbackQuery) -> None:
    from handlers.commands import cmd_quote

    await cmd_quote(callback.message)
    await safe_answer(callback)


@router.callback_query(F.data == "tool_fact", F.message.chat.type == "private")
async def process_tool_fact(callback: types.CallbackQuery) -> None:
    from handlers.commands import cmd_fact

    await cmd_fact(callback.message)
    await safe_answer(callback)


@router.callback_query(F.data == "tool_about", F.message.chat.type == "private")
async def process_tool_about(callback: types.CallbackQuery) -> None:
    from handlers.commands import cmd_about

    await cmd_about(callback.message)
    await safe_answer(callback)


@router.callback_query(F.data == "tool_weather", F.message.chat.type == "private")
async def process_tool_weather(callback: types.CallbackQuery) -> None:
    await send_text_menu(
        callback.message,
        TOOL_WEATHER_TEXT,
        get_weather_keyboard(),
        disable_web_page_preview=True,
    )
    await safe_answer(callback)


@router.callback_query(
    F.data.in_({"tool_schedule", "schedule_pairs"}),
    F.message.chat.type == "private",
)
async def process_tool_schedule(callback: types.CallbackQuery) -> None:
    await send_text_menu(
        callback.message,
        PAIRS_MENU,
        get_pairs_menu(),
    )
    await safe_answer(callback)


@router.callback_query(F.data == "tool_teacher", F.message.chat.type == "private")
async def process_tool_teacher(callback: types.CallbackQuery, state: FSMContext) -> None:
    from handlers.commands import TeacherState

    await send_text_menu(
        callback.message,
        TEACHER_TOOL_TEXT,
        get_back_keyboard("Назад в инструменты", "menu_tools", ICON_TOOLS),
    )
    await state.set_state(TeacherState.waiting_for_query)
    await safe_answer(callback)


@router.callback_query(F.data == "menu_main", F.message.chat.type == "private")
async def process_back(callback: types.CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await safe_delete(callback.message)
    await send_main_menu(callback.message, MAIN_MENU_TEXT)
    await safe_answer(callback)


@router.callback_query(
    F.data.in_(set(STUB_TEXTS)),
    F.message.chat.type == "private",
)
async def process_stubs(callback: types.CallbackQuery) -> None:
    if callback.data == "student_site":
        keyboard = get_site_keyboard()
    elif callback.data in {"site_schedule", "site_labs"}:
        keyboard = get_site_branch_keyboard()
    elif callback.data in {"student_software", "student_center"}:
        keyboard = get_resources_item_keyboard()
    elif callback.data == "docs_pass":
        keyboard = get_docs_pass_keyboard()
    elif callback.data in {"docs_pass_app", "docs_pass_atm"}:
        keyboard = get_docs_pass_branch_keyboard()
    elif callback.data == "docs_sport":
        keyboard = get_docs_sport_keyboard()
    elif callback.data == "student_sport":
        keyboard = get_sport_keyboard()
    elif callback.data.startswith("docs_"):
        keyboard = get_docs_item_keyboard()
    else:
        keyboard = get_back_keyboard(
            "Назад к первокурснику", "menu_student", ICON_STUDENT
        )

    text = STUB_TEXTS.get(callback.data, STUB_FALLBACK_TEXT)

    if callback.data == "docs_military":
        await send_cached_photo(callback.message, config.IMG_DOCS_MILITARY, text, keyboard)
    elif callback.data == "docs_pass":
        await send_cached_photo(
            callback.message, config.IMG_PASS_TUTORIAL, text, keyboard
        )
    elif callback.data == "docs_pass_app":
        await send_cached_video(
            callback.message, config.MEDIA_PASS_APP, text, keyboard
        )
    elif callback.data == "docs_pass_atm":
        await send_cached_video(
            callback.message, config.MEDIA_PASS_ATM, text, keyboard
        )
    elif callback.data == "site_schedule":
        await send_cached_video(
            callback.message, config.MEDIA_SITE_SCHEDULE, text, keyboard
        )
    elif callback.data == "site_labs":
        await send_cached_video(
            callback.message, config.MEDIA_SITE_LABS, text, keyboard
        )
    else:
        await send_text_menu(
            callback.message,
            text,
            keyboard,
            disable_web_page_preview=True,
        )
    await safe_answer(callback)


@router.message(F.chat.type == "private")
async def catch_all_messages(message: types.Message, state: FSMContext) -> None:
    await state.clear()
    await safe_delete(message)
    await send_main_menu(message, MAIN_MENU_TEXT)
