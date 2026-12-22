import html
import logging
import random
import re

from aiogram import F, Router, types
from aiogram.filters import Command, StateFilter
from aiogram.fsm.state import State, StatesGroup, default_state

from data.about.texts import ABOUT_TEXT
from data.bells import status_text
from data.teachers import MIN_QUERY, people_count, search as search_teachers
from data.emoji import ICON_TOOLS
from data.developers import DEVELOPERS_TEXT
from data.facts import FACT_TEMPLATE, FACTS
from data.greetings import (
    GOODBYE,
    GOODBYE_REPLY,
    GREETINGS,
    HELLO_REPLY,
    HOW_ARE_YOU,
    HOW_ARE_YOU_REPLY,
    THANKS,
    THANKS_REPLY,
    WHO_ARE_YOU,
    WHO_REPLY,
)
from data.quotes import QUOTE_EMOJIS, QUOTE_TEMPLATE, QUOTES
from data.weather import WMO_CODES, texts as weather_texts
from services import reputation
from services.media import send_cached_photo
from services.weather_client import get_session
from services.keyboards import (
    get_about_keyboard,
    get_developers_about_keyboard,
    get_developers_anon_keyboard,
    get_back_keyboard,
    get_weather_command_keyboard,
    get_weather_error_command_keyboard,
    get_weather_error_keyboard,
    get_weather_result_keyboard,
    get_teacher_error_keyboard,
    get_back_menu,
    get_bell_command_keyboard,
)
from services.utils import (
    cooldown_left,
    cooldown_reset,
    delete_previous_bot_message,
    safe_answer,
    safe_delete,
)
from system import config
from state import storage as bot_state

router = Router()


class CityNotFound(Exception):
    pass


class TeacherState(StatesGroup):
    waiting_for_query = State()



@router.message(Command("about"), F.chat.type == "private")
async def cmd_about(message: types.Message):
    text = ABOUT_TEXT
    await safe_delete(message)
    await send_cached_photo(message, config.IMG_ABOUT, text, get_about_keyboard())

@router.message(Command("developers"), F.chat.type == "private")
async def cmd_developers(message: types.Message):
    await safe_delete(message)
    await delete_previous_bot_message(message.bot, message.chat.id)
    await send_cached_photo(
        message, config.IMG_DEVELOPERS, DEVELOPERS_TEXT, get_back_menu()
    )


@router.callback_query(
    F.data.in_({"about_developers", "faq_developers"}),
    F.message.chat.type == "private",
)
async def process_developers_screen(callback: types.CallbackQuery):
    await delete_previous_bot_message(callback.bot, callback.message.chat.id)

    keyboard = (
        get_developers_about_keyboard()
        if callback.data == "about_developers"
        else get_developers_anon_keyboard()
    )

    await send_cached_photo(
        callback.message, config.IMG_DEVELOPERS, DEVELOPERS_TEXT, keyboard
    )
    await safe_answer(callback)


@router.message(Command("quote"), F.chat.type == "private")
async def cmd_quote(message: types.Message):

    quote = random.choice(QUOTES)
    random_emoji_id, fallback_emoji = random.choice(QUOTE_EMOJIS)

    text = (
        f"<tg-emoji emoji-id='{random_emoji_id}'>{fallback_emoji}</tg-emoji> "
        + QUOTE_TEMPLATE.format(quote=quote)
    )

    await safe_delete(message)
    await delete_previous_bot_message(message.bot, message.chat.id)
    sent_message = await message.answer(text=text, reply_markup=get_back_keyboard("Назад в инструменты", "menu_tools", ICON_TOOLS), disable_web_page_preview=True)
    bot_state.last_messages[message.chat.id] = sent_message.message_id

@router.message(Command("fact"), F.chat.type == "private")
async def cmd_fact(message: types.Message):

    fact = random.choice(FACTS)
    random_emoji_id, fallback_emoji = random.choice(QUOTE_EMOJIS)

    text = (
        f"<tg-emoji emoji-id='{random_emoji_id}'>{fallback_emoji}</tg-emoji> "
        + FACT_TEMPLATE.format(fact=fact)
    )

    await safe_delete(message)
    await delete_previous_bot_message(message.bot, message.chat.id)
    sent_message = await message.answer(text=text, reply_markup=get_back_keyboard("Назад в инструменты", "menu_tools", ICON_TOOLS), disable_web_page_preview=True)
    bot_state.last_messages[message.chat.id] = sent_message.message_id

def _teacher_text(query: str) -> tuple[str, bool]:
    if len(query) < MIN_QUERY:
        return (
            "<tg-emoji emoji-id='5379999674193172777'>🔎</tg-emoji> <b>Поиск преподавателя</b>\n\n"
            "Напишите <b>фамилию</b> или <b>ФИО</b> после команды, например:\n"
            "<code>/teacher Иванов</code>\n"
            "<code>/teacher Абомелик</code>\n\n"
            f"<blockquote><tg-emoji emoji-id='5222079954421818267'>🆒</tg-emoji> В базе находится <b>{people_count()}</b> преподавателей!</blockquote>",
            False,
        )
    found = search_teachers(query)
    by_surname_only = False
    if not found and len(query.split()) > 1:
        found = search_teachers(query.split()[0])
        by_surname_only = bool(found)
    if not found:
        return (
            f"<tg-emoji emoji-id='5440660757194744323'>‼️</tg-emoji> По запросу «<b>{html.escape(query)}</b>» никого не нашёл!\n\n"
            "<i>Попробуйте только фамилию или проверьте написание...</i>",
            True,
        )
    blocks = [f"<tg-emoji emoji-id='5379999674193172777'>🔎</tg-emoji> <b>Поиск: «{html.escape(query)}»</b>"]
    for index, person in enumerate(found):
        block = [f"<b>{html.escape(person['name'])}</b>"]
        if person.get("position"):
            block.append(html.escape(person["position"]))
        extra = " · ".join(
            html.escape(value)
            for value in (person.get("degree"), person.get("rank"))
            if value
        )
        if extra:
            block.append(f"<i>{extra}</i>")
        if person.get("url"):
            block.append(
                f"<a href='{html.escape(person['url'])}'>"
                "Профиль на сайте</a>"
            )
        block_text = "\n".join(block)
        if index == 0:
            block_text = f"<blockquote>{block_text}</blockquote>"
        blocks.append(block_text)
    if by_surname_only:
        blocks.append(
            "<blockquote><tg-emoji emoji-id='5440660757194744323'>‼️</tg-emoji> Точного совпадения <b>по имени</b> нет — показаны люди с такой фамилией.</blockquote>"
        )
    if len(found) == 5:
        blocks.append("<blockquote><tg-emoji emoji-id='5397782960512444700'>📌</tg-emoji> Показаны <b>первые 5</b>. Уточните запрос, если это не то...</blockquote>")
    return "\n\n".join(blocks), False


async def _reply_teacher(message: types.Message, query: str):
    await safe_delete(message)
    await delete_previous_bot_message(message.bot, message.chat.id)
    text, is_error = _teacher_text(query)
    sent_message = await message.answer(
        text=text,
        reply_markup=(
            get_teacher_error_keyboard()
            if is_error
            else get_back_keyboard("Назад в инструменты", "menu_tools", ICON_TOOLS)
        ),
        disable_web_page_preview=True,
    )
    bot_state.last_messages[message.chat.id] = sent_message.message_id


@router.message(Command("teacher"), F.chat.type == "private")
async def cmd_teacher(message: types.Message):
    parts = message.text.split(maxsplit=1)
    query = parts[1].strip() if len(parts) > 1 else ""
    await _reply_teacher(message, query)


@router.message(
    TeacherState.waiting_for_query,
    F.chat.type == "private",
    F.text,
    ~F.text.startswith("/"),
)
async def process_teacher_query(message: types.Message):
    await _reply_teacher(message, (message.text or "").strip())


@router.message(Command("bell"), F.chat.type == "private")
async def cmd_bell(message: types.Message):
    await safe_delete(message)
    await delete_previous_bot_message(message.bot, message.chat.id)

    sent_message = await message.answer(
        text=status_text(),
        reply_markup=get_bell_command_keyboard(),
            disable_web_page_preview=True,
        )
    bot_state.last_messages[message.chat.id] = sent_message.message_id


@router.message(Command("weather"), F.chat.type == "private")
async def cmd_weather(message: types.Message):
    args = message.text.split(maxsplit=1)
    city = args[1].strip()[:60] if len(args) > 1 else None
    city = city or None

    await safe_delete(message)
    await _weather_flow(
        message, city, from_command=True, user_id=message.from_user.id
    )


@router.callback_query(F.data == "tool_weather_near", F.message.chat.type == "private")
async def process_weather_near(callback: types.CallbackQuery):
    await _weather_flow(
        callback.message, None, from_command=False, user_id=callback.from_user.id
    )
    await safe_answer(callback)


@router.callback_query(F.data == "weather_now_command", F.message.chat.type == "private")
async def process_weather_now_command(callback: types.CallbackQuery):
    await _weather_flow(
        callback.message, None, from_command=True, user_id=callback.from_user.id
    )
    await safe_answer(callback)


async def _weather_flow(
    message: types.Message,
    city: str | None,
    *,
    from_command: bool,
    user_id: int,
) -> None:
    is_default = city is None

    if not reputation.has_unlimited(user_id):
        left = cooldown_left(user_id, "weather", 30)
        if left:
            await delete_previous_bot_message(message.bot, message.chat.id)
            sent_message = await message.answer(
                text=weather_texts.WEATHER_COOLDOWN.format(seconds=left),
                reply_markup=(
                    get_weather_error_command_keyboard() if from_command
                    else get_weather_error_keyboard()
                ),
                disable_web_page_preview=True,
            )
            bot_state.last_messages[message.chat.id] = sent_message.message_id
            return

    await delete_previous_bot_message(message.bot, message.chat.id)

    if is_default:
        wait_msg = await message.answer(
            weather_texts.WAIT_DEFAULT, disable_web_page_preview=True
        )
    else:
        wait_msg = await message.answer(
            weather_texts.WAIT_CITY.format(city=html.escape(city)),
            disable_web_page_preview=True,
        )

    try:
        session = get_session()
        if is_default:
            lat, lon = 54.3190, 48.3914
            resolved_name = weather_texts.DEFAULT_LOCATION_NAME
        else:
            async with session.get(
                "https://geocoding-api.open-meteo.com/v1/search",
                params={
                    "name": city,
                    "count": 1,
                    "language": "ru",
                    "format": "json",
                },
            ) as geo_response:
                if geo_response.status != 200:
                    raise Exception(weather_texts.SERVICE_UNAVAILABLE)
                geo_data = await geo_response.json()
                if not geo_data.get('results'):
                    raise CityNotFound(city)
                location = geo_data['results'][0]
                lat, lon = location['latitude'], location['longitude']
                resolved_name = location['name']

        weather_url = (
            f"https://api.open-meteo.com/v1/forecast?"
            f"latitude={lat}&longitude={lon}"
            f"&current=temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m"
            f"&timezone=auto"
        )
        async with session.get(weather_url) as weather_response:
            if weather_response.status != 200:
                raise Exception(weather_texts.SERVICE_UNAVAILABLE)
            data = await weather_response.json()

        current = data['current']
        weather_code = current['weather_code']
        description = WMO_CODES.get(weather_code, weather_texts.UNKNOWN_DESCRIPTION)

        wind_kmh = current['wind_speed_10m']
        wind_ms = float(wind_kmh) / 3.6

        text = weather_texts.RESULT.format(
            name=resolved_name if is_default else html.escape(resolved_name),
            description=description,
            temp=current["temperature_2m"],
            feels=current["apparent_temperature"],
            humidity=current["relative_humidity_2m"],
            wind_ms=wind_ms,
            wind_kmh=wind_kmh,
        )

        try:
            await wait_msg.delete()
        except Exception:
            logging.debug("Не удалось удалить сообщение ожидания погоды.")

        sent_message = await message.answer(
            text=text,
            reply_markup=(
                get_weather_command_keyboard() if from_command
                else get_weather_result_keyboard()
            ),
            disable_web_page_preview=True,
        )
        bot_state.last_messages[message.chat.id] = sent_message.message_id

    except CityNotFound as error:
        try:
            await wait_msg.delete()
        except Exception:
            logging.debug("Не удалось удалить сообщение ожидания погоды.")

        cooldown_reset(user_id, "weather")
        await delete_previous_bot_message(message.bot, message.chat.id)
        sent_message = await message.answer(
            text=weather_texts.CITY_NOT_FOUND.format(
                city=html.escape(str(error))
            ),
            reply_markup=(
                get_weather_error_command_keyboard() if from_command
                else get_weather_error_keyboard()
            ),
            disable_web_page_preview=True,
        )
        bot_state.last_messages[message.chat.id] = sent_message.message_id

    except Exception as e:
        try:
            await wait_msg.delete()
        except Exception:
            logging.debug("Не удалось удалить сообщение ожидания погоды.")

        await delete_previous_bot_message(message.bot, message.chat.id)
        sent_message = await message.answer(
            text=weather_texts.ERROR_TEXT,
            reply_markup=(
                get_weather_error_command_keyboard() if from_command
                else get_weather_error_keyboard()
            ),
            disable_web_page_preview=True,
        )
        bot_state.last_messages[message.chat.id] = sent_message.message_id
        logging.error(f"Ошибка погоды: {e}")


def _normalize(text: str) -> str:
    return re.sub(r"[^\w\s]", " ", text.lower())


def _matches(text: str, phrases: set[str]) -> bool:
    words = _normalize(text).split()
    for phrase in phrases:
        prepared = _normalize(phrase).split()
        if not prepared:
            continue
        length = len(prepared)
        if any(
            words[index:index + length] == prepared
            for index in range(len(words) - length + 1)
        ):
            return True
    return False


async def _reply(message: types.Message, reply: str) -> None:
    await safe_delete(message)
    await delete_previous_bot_message(message.bot, message.chat.id)
    sent_message = await message.answer(
        reply,
        reply_markup=get_back_menu(),
            disable_web_page_preview=True,
        )
    bot_state.last_messages[message.chat.id] = sent_message.message_id


@router.message(
    StateFilter(default_state),
    lambda message: message.text and _matches(message.text, HOW_ARE_YOU),
    F.chat.type == "private",
)
async def text_how_are_you(message: types.Message):
    await _reply(message, HOW_ARE_YOU_REPLY)


@router.message(
    StateFilter(default_state),
    lambda message: message.text and _matches(message.text, WHO_ARE_YOU),
    F.chat.type == "private",
)
async def text_who_are_you(message: types.Message):
    await _reply(message, WHO_REPLY)


@router.message(
    StateFilter(default_state),
    lambda message: message.text and _matches(message.text, THANKS),
    F.chat.type == "private",
)
async def text_thanks(message: types.Message):
    await _reply(message, THANKS_REPLY)


@router.message(
    StateFilter(default_state),
    lambda message: message.text and _matches(message.text, GOODBYE),
    F.chat.type == "private",
)
async def text_goodbye(message: types.Message):
    await _reply(message, GOODBYE_REPLY)


@router.message(
    StateFilter(default_state),
    lambda message: message.text and _matches(message.text, GREETINGS),
    F.chat.type == "private",
)
async def text_hello(message: types.Message):
    await _reply(message, HELLO_REPLY)