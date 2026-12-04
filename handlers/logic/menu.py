"""Главное меню, раздел «Я — первокурсник» и «Инструменты»."""

from aiogram import F, Router, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext

from data.emoji import ICON_NAV, ICON_STUDENT, ICON_TOOLS
from data.menu import (
    DOCS_MENU_TEXT,
    FAQ_MENU_TEXT,
    MAIN_MENU_TEXT,
    NAVIGATION_MENU_TEXT,
    RESOURCES_MENU_TEXT,
    STUDENT_MENU_TEXT,
    TOOLS_MENU_TEXT,
)
from data.stubs import STUB_TEXTS
from handlers.logic.common import send_main_menu, send_text_menu
from services.keyboards import (
    get_back_keyboard,
    get_docs_item_keyboard,
    get_resources_item_keyboard,
    get_back_menu,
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
    await state.clear()
    await safe_delete(message)
    await send_main_menu(message, MAIN_MENU_TEXT)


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
        "<tg-emoji emoji-id='5399913388845322366'>🌤</tg-emoji> <b>Погода</b>\n\n"
        "Данная функция <b>определяет погоду</b> по запросу, используя бесплатный сервис «<a href='https://open-meteo.com'>Open–Meteo</a>».\n\n"
        "Чтобы воспользоваться ею, введите /weather, чтобы узнать погоду <u>около УлГТУ</u>, или <code>/weather &lt;город&gt;</code> — для <u>другого места</u>.",
        get_back_keyboard("Назад в инструменты", "menu_tools", ICON_TOOLS),
    )
    await safe_answer(callback)


@router.callback_query(F.data == "tool_teacher", F.message.chat.type == "private")
async def process_tool_teacher(callback: types.CallbackQuery) -> None:
    await send_text_menu(
        callback.message,
        "<tg-emoji emoji-id='5379999674193172777'>🔎</tg-emoji> "
        "<b>Поиск преподавателя</b>\n\n"
        "Данная функция позволяет с помощью официального перечня преподавателей <b>узнать ФИО того или иного преподавателя</b> и <b>получить ссылку на его резюме</b> на <a href='https://ulstu.ru/teachers/'>сайте УлГТУ</a>.\n\n"
        "Введите <code>/teacher &lt;Фамилия&gt;</code> или <code>/teacher &lt;Имя&gt;</code>, и бот отправит все совпадения.\n\n"
        "<blockquote><tg-emoji emoji-id='5451636889717062286'>✨</tg-emoji>Сейчас в базе данных хранится информация более чем о <b>570 преподавателях</b>!</blockquote>",
        get_back_keyboard("Назад в инструменты", "menu_tools", ICON_TOOLS),
    )
    await safe_answer(callback)


@router.callback_query(F.data == "menu_main", F.message.chat.type == "private")
async def process_back(callback: types.CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    # Удаляем сообщение с кнопкой, чтобы оно не зависло
    await safe_delete(callback.message)
    await send_main_menu(callback.message, MAIN_MENU_TEXT)
    await safe_answer(callback)


@router.callback_query(
    F.data.in_(set(STUB_TEXTS)),
    F.message.chat.type == "private",
)
async def process_stubs(callback: types.CallbackQuery) -> None:
    if callback.data == "menu_leaders":
        keyboard = get_back_menu()
    elif callback.data == "student_site":
        keyboard = get_back_keyboard(
            "Назад в навигацию", "menu_navigation", ICON_NAV
        )
    elif callback.data in {"student_software", "student_center"}:
        keyboard = get_resources_item_keyboard()
    elif callback.data.startswith("docs_"):
        keyboard = get_docs_item_keyboard()
    else:
        keyboard = get_back_keyboard(
            "Назад к первокурснику", "menu_student", ICON_STUDENT
        )

    await send_text_menu(
        callback.message,
        STUB_TEXTS.get(callback.data, "Этот раздел в разработке."),
        keyboard,
    )
    await safe_answer(callback)


@router.message(F.chat.type == "private")
async def catch_all_messages(message: types.Message, state: FSMContext) -> None:
    await state.clear()
    await safe_delete(message)
    await send_main_menu(message, MAIN_MENU_TEXT)
