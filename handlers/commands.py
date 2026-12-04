import html
import logging
import random
import re

import aiohttp
from aiogram import F, Router, types
from aiogram.filters import Command

from data.bells import status_text
from data.teachers import MIN_QUERY, people_count, search as search_teachers
from data.emoji import ICON_TOOLS, WEATHER_EMOJIS
from data.facts import FACTS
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
from data.quotes import QUOTES
from data.weather import WMO_CODES
from services.media import send_cached_photo
from services.keyboards import (
    get_back_keyboard,
    get_back_menu,
    get_bell_command_keyboard,
)
from services.utils import delete_previous_bot_message, safe_delete
from system import config
from state import storage as bot_state

router = Router()


def _weather_emoji(key: str, fallback: str) -> str:
    return (
        f"<tg-emoji emoji-id='{WEATHER_EMOJIS[key]}'>{fallback}</tg-emoji>"
    )


@router.message(Command("about"), F.chat.type == "private")
async def cmd_about(message: types.Message):
    text = (
        "<tg-emoji emoji-id='5422439311196834318'>💡</tg-emoji> <b>«Студпомощник»</b> — <b>удобный карманный справочник</b> для <b>первокурсников</b> <a href='https://ulstu.ru'>УлГТУ</a>. Он решает проблему разрозненной и сложной подачи информации: <b>вместо долгих поисков по сайту</b> или <b>неловких вопросов куратору</b>, студент получает <b>чёткие пошаговые инструкции</b> прямо в мессенджере.\n\n"
        "<tg-emoji emoji-id='5325547803936572038'>✨</tg-emoji> <b>Команда:</b> <a href='https://t.me/daikuuu'>Паргунькин</a>, <a href='https://t.me/ramiskooo'>Хусейнов</a>, <a href='https://t.me/Arthur_Krm'>Каримов</a>, <a href='https://t.me/k0lhozn1ck'>Романов</a>\n"
        "<tg-emoji emoji-id='5447410659077661506'>🌐</tg-emoji> <b>Ссылка:</b> <a href='https://t.me/helper_ulstu_bot'>@helper_ulstu_bot</a>\n"
        "<tg-emoji emoji-id='5341715473882955310'>⚙️</tg-emoji> <b>Версия:</b> 0.8.5, бета–тест"
    )
    await safe_delete(message)
    await send_cached_photo(message, config.IMG_ABOUT, text, get_back_menu())

@router.message(Command("quote"), F.chat.type == "private")
async def cmd_quote(message: types.Message):
    emojis = [
        ("5197434882321567830", "💵"),
        ("5197369495739455200", "💻"),
        ("5377505475015235101", "🚀"),
        ("5377775044342599336", "🔥"),
        ("5197161121106123533", "🧠"),
        ("5377746319601324795", "🎯"),
        ("5379773896352355687", "⭐")
    ]

    quote = random.choice(QUOTES)
    random_emoji_id, fallback_emoji = random.choice(emojis)

    text = (
        f"<tg-emoji emoji-id='{random_emoji_id}'>{fallback_emoji}</tg-emoji> "
        f"<b>Цитата дня:</b>\n\n<blockquote>{quote}</blockquote>"
    )
    
    await safe_delete(message)
    await delete_previous_bot_message(message.bot, message.chat.id)
    sent_message = await message.answer(text=text, reply_markup=get_back_keyboard("Назад в инструменты", "menu_tools", ICON_TOOLS))
    bot_state.last_messages[message.chat.id] = sent_message.message_id

@router.message(Command("fact"), F.chat.type == "private")
async def cmd_fact(message: types.Message):
    facts = FACTS

    emojis = [
        ("5395695537687123235", "💡"),
        ("5361741454685256344", "🤔"),
        ("5334544901428229844", "🔥"),
        ("5431609822288033666", "🚀"),
        ("5269531045165816230", "🤯"),
        ("5391112412445288650", "🧠"),
        ("5210956306952758910", "✨"),
        ("5377535110289576661", "📚")
    ]

    fact = random.choice(facts)
    random_emoji_id, fallback_emoji = random.choice(emojis)

    text = (
        f"<tg-emoji emoji-id='{random_emoji_id}'>{fallback_emoji}</tg-emoji> "
        f"<b>А вы знали, что...</b>\n\n<blockquote>{fact}</blockquote>"
    )
    
    await safe_delete(message)
    await delete_previous_bot_message(message.bot, message.chat.id)
    sent_message = await message.answer(text=text, reply_markup=get_back_keyboard("Назад в инструменты", "menu_tools", ICON_TOOLS))
    bot_state.last_messages[message.chat.id] = sent_message.message_id

@router.message(Command("teacher"), F.chat.type == "private")
async def cmd_teacher(message: types.Message):
    parts = message.text.split(maxsplit=1)
    query = parts[1].strip() if len(parts) > 1 else ""

    await safe_delete(message)
    await delete_previous_bot_message(message.bot, message.chat.id)

    if len(query) < MIN_QUERY:
        text = (
            "<tg-emoji emoji-id='5379999674193172777'>🔎</tg-emoji> <b>Поиск преподавателя</b>\n\n"
            "Напишите <b>фамилию</b> или <b>ФИО</b> после команды, например:\n"
            "<code>/teacher Иванов</code>\n"
            "<code>/teacher Абомелик</code>\n\n"
            f"<blockquote><tg-emoji emoji-id='5222079954421818267'>🆒</tg-emoji> В базе находится <b>{people_count()}</b> преподавателей!</blockquote>"
        )
    else:
        found = search_teachers(query)
        by_surname_only = False
        if not found and len(query.split()) > 1:
            found = search_teachers(query.split()[0])
            by_surname_only = bool(found)
        if not found:
            text = (
                f"<tg-emoji emoji-id='5440660757194744323'>‼️</tg-emoji> По запросу «<b>{html.escape(query)}</b>» никого не нашёл!\n\n"
                "<i>Попробуйте только фамилию или проверьте написание...</i>"
            )
        else:
            blocks = [f"<tg-emoji emoji-id='5379999674193172777'>🔎</tg-emoji> <b>Поиск: «{html.escape(query)}»</b>"]
            for person in found:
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
                    block.append(f"<a href='{person['url']}'>Профиль на сайте</a>")
                blocks.append("\n".join(block))
            if by_surname_only:
                blocks.append(
                    "<blockquote><tg-emoji emoji-id='5440660757194744323'>‼️</tg-emoji> Точного совпадения <b>по имени</b> нет — показаны люди с такой фамилией.</blockquote>"
                )
            if len(found) == 5:
                blocks.append("<blockquote><tg-emoji emoji-id='5397782960512444700'>📌</tg-emoji> Показаны <b>первые 5</b>. Уточните запрос, если это не то...</blockquote>")
            text = "\n\n".join(blocks)

    sent_message = await message.answer(
        text=text,
        reply_markup=get_back_keyboard("Назад в инструменты", "menu_tools", ICON_TOOLS),
        disable_web_page_preview=True,
    )
    bot_state.last_messages[message.chat.id] = sent_message.message_id


@router.message(Command("bell"), F.chat.type == "private")
async def cmd_bell(message: types.Message):
    await safe_delete(message)
    await delete_previous_bot_message(message.bot, message.chat.id)

    sent_message = await message.answer(
        text=status_text(),
        reply_markup=get_bell_command_keyboard(),
    )
    bot_state.last_messages[message.chat.id] = sent_message.message_id


@router.message(Command("weather"), F.chat.type == "private")
async def cmd_weather(message: types.Message):
    args = message.text.split(maxsplit=1)
    
    if len(args) > 1:
        city = args[1].strip()
        is_default = False
    else:
        city = "УлГТУ"
        is_default = True
        
    await safe_delete(message)
    await delete_previous_bot_message(message.bot, message.chat.id)
    
    if is_default:
        wait_msg = await message.answer(
            f"<i>{_weather_emoji('wait', '⌛️')} "
            "Запрашиваю погоду около УлГТУ...</i>"
        )
    else:
        wait_msg = await message.answer(
            f"<i>{_weather_emoji('wait', '⌛️')} "
            f"Запрашиваю погоду для «{city}»...</i>"
        )
    
    try:
        async with aiohttp.ClientSession() as session:
            if is_default:
                lat, lon = 54.3190, 48.3914
                resolved_name = "УлГТУ (<i>Северный Венец</i>)"
            else:
                geo_url = (
                    f"https://geocoding-api.open-meteo.com/v1/search"
                    f"?name={city}&count=1&language=ru&format=json"
                )
                async with session.get(geo_url, timeout=10) as geo_response:
                    geo_data = await geo_response.json()
                    if not geo_data.get('results'):
                        raise Exception(f"Город «{city}» не найден")
                    location = geo_data['results'][0]
                    lat, lon = location['latitude'], location['longitude']
                    resolved_name = location['name']

            weather_url = (
                f"https://api.open-meteo.com/v1/forecast?"
                f"latitude={lat}&longitude={lon}"
                f"&current=temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m"
                f"&timezone=auto"
            )
            async with session.get(weather_url, timeout=10) as weather_response:
                if weather_response.status != 200:
                    raise Exception("Сервис погоды временно недоступен")
                data = await weather_response.json()

        current = data['current']
        weather_code = current['weather_code']
        description = WMO_CODES.get(weather_code, "Неизвестно")
        
        wind_kmh = current['wind_speed_10m']
        wind_ms = float(wind_kmh) / 3.6
        
        text = (
            f"{_weather_emoji('location', '📍')} "
            f"<b>Погода: {resolved_name}</b>\n\n"
            f"<blockquote>{description}</blockquote>\n"
            f"{_weather_emoji('thermometer', '🌡')} "
            f"<b>Температура:</b> {current['temperature_2m']}°C "
            f"(<i>ощущается как {current['apparent_temperature']}°C</i>)\n"
            f"{_weather_emoji('humidity', '💧')} "
            f"<b>Влажность:</b> {current['relative_humidity_2m']}%\n"
            f"{_weather_emoji('wind', '💨')} "
            f"<b>Ветер:</b> {wind_ms:.1f} м/с "
            f"(<i>{wind_kmh} км/ч</i>)"
        )
        
        await wait_msg.delete()
        sent_message = await message.answer(text=text, reply_markup=get_back_keyboard("Назад в инструменты", "menu_tools", ICON_TOOLS))
        bot_state.last_messages[message.chat.id] = sent_message.message_id

    except Exception as e:
        await wait_msg.delete()
        error_text = (
            f"{_weather_emoji('error', '🤕')} "
            "Не удалось получить погоду!\n"
            "Проверьте название города или попробуйте позже..."
        )
        sent_message = await message.answer(text=error_text, reply_markup=get_back_keyboard("Назад в инструменты", "menu_tools", ICON_TOOLS))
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
    )
    bot_state.last_messages[message.chat.id] = sent_message.message_id


@router.message(
    lambda message: message.text and _matches(message.text, HOW_ARE_YOU),
    F.chat.type == "private",
)
async def text_how_are_you(message: types.Message):
    await _reply(message, HOW_ARE_YOU_REPLY)


@router.message(
    lambda message: message.text and _matches(message.text, WHO_ARE_YOU),
    F.chat.type == "private",
)
async def text_who_are_you(message: types.Message):
    await _reply(message, WHO_REPLY)


@router.message(
    lambda message: message.text and _matches(message.text, THANKS),
    F.chat.type == "private",
)
async def text_thanks(message: types.Message):
    await _reply(message, THANKS_REPLY)


@router.message(
    lambda message: message.text and _matches(message.text, GOODBYE),
    F.chat.type == "private",
)
async def text_goodbye(message: types.Message):
    await _reply(message, GOODBYE_REPLY)


@router.message(
    lambda message: message.text and _matches(message.text, GREETINGS),
    F.chat.type == "private",
)
async def text_hello(message: types.Message):
    await _reply(message, HELLO_REPLY)