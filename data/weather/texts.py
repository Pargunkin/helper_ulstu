"""Все тексты домена «Погода». Здесь и только здесь."""

from data.emoji import WEATHER_EMOJIS


def _e(key: str, fallback: str) -> str:
    return f"<tg-emoji emoji-id='{WEATHER_EMOJIS[key]}'>{fallback}</tg-emoji>"


# Экран раздела «Погода» (кнопка в «Инструментах»)
TOOL_WEATHER_TEXT = (
    "<tg-emoji emoji-id='5399913388845322366'>🌤</tg-emoji> <b>Погода</b>\n\n"
    "Данная функция <b>определяет погоду</b> по запросу, используя бесплатный сервис "
    "«<a href='https://open-meteo.com'>Open–Meteo</a>».\n\n"
    "Чтобы воспользоваться ею, нажмите на кнопку ниже или введите /weather, чтобы узнать погоду <b>около УлГТУ</b>, "
    "или <code>/weather &lt;город&gt;</code> — для <b>другого места</b>."
)

# Ожидание ответа
WAIT_DEFAULT = f"<i>{_e('wait', '⌛️')} Запрашиваю погоду около УлГТУ...</i>"
WAIT_CITY = f"<i>{_e('wait', '⌛️')} Запрашиваю погоду для «{{city}}»...</i>"

# Названия мест
DEFAULT_LOCATION_NAME = "УлГТУ (<i>Северный Венец</i>)"

# Результат
RESULT = (
    f"{_e('location', '📍')} <b>Погода: {{name}}</b>\n\n"
    "<blockquote>{description}</blockquote>\n"
    f"{_e('thermometer', '🌡')} "
    "<b>Температура:</b> {temp}°C (<i>ощущается как {feels}°C</i>)\n"
    f"{_e('humidity', '💧')} "
    "<b>Влажность:</b> {humidity}%\n"
    f"{_e('wind', '💨')} "
    "<b>Ветер:</b> {wind_ms:.1f} м/с (<i>{wind_kmh} км/ч</i>)"
)

# Ошибки
ERROR_TEXT = (
    f"{_e('error', '🤕')} "
    "<b>Не удалось получить погоду!</b> Проверьте название города или попробуйте позже..."
)
CITY_NOT_FOUND = "Город «{city}» не найден"
SERVICE_UNAVAILABLE = "Сервис погоды временно недоступен"
UNKNOWN_DESCRIPTION = "Неизвестно"

WEATHER_COOLDOWN = (
    "<tg-emoji emoji-id='5210952531676504517'>❌</tg-emoji> Погоду можно запрашивать <b>не чаще</b> раза в 30 секунд. Подождите ещё {seconds} сек. и попробуйте снова..."
)
