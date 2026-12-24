TEACHER_TOOL_TEXT = (
    "<tg-emoji emoji-id='5379999674193172777'>🔎</tg-emoji> <b>Поиск преподавателя</b>\n"
    '\n'
    "Данная функция позволяет с помощью официального перечня преподавателей <b>узнать ФИО того или иного преподавателя</b> и <b>получить ссылку на его резюме</b> на <a href='https://ulstu.ru/teachers/'>сайте УлГТУ</a>.\n"
    '\n'
    'Введите <b>имя</b>, <b>фамилию</b> или <b>отчество</b> преподавателя или воспользуйтесь командой <code>/teacher &lt;Инициалы&gt;</code>, и бот отправит все совпадения.\n'
    '\n'
    "<blockquote><tg-emoji emoji-id='5451636889717062286'>✨</tg-emoji>Сейчас в базе данных хранится информация более чем о <b>570 преподавателях</b>!</blockquote>"
)

TEACHER_HELP_TEXT = (
    "<tg-emoji emoji-id='5379999674193172777'>🔎</tg-emoji> <b>Поиск преподавателя</b>\n\n"
    "Пустая команда <b><u>НЕ</u></b> сработает! Напишите <b>фамилию</b> или <b>ФИО</b> после команды, например: "
    "<code>/teacher Иванов</code> или <code>/teacher Абомелик</code>\n\n"
    "<blockquote><tg-emoji emoji-id='5222079954421818267'>🆒</tg-emoji> В базе находится <b>{count}</b> преподавателей!</blockquote>"
)
TEACHER_NOT_FOUND = (
    "<tg-emoji emoji-id='5440660757194744323'>‼️</tg-emoji> По запросу «<b>{query}</b>» никого не нашёл!\n\n"
    "<i>Попробуйте только фамилию или проверьте написание...</i>"
)
TEACHER_RESULTS_TITLE = (
    "<tg-emoji emoji-id='5379999674193172777'>🔎</tg-emoji> <b>Поиск: «{query}»</b>"
)
TEACHER_BY_SURNAME_NOTE = (
    "<blockquote><tg-emoji emoji-id='5440660757194744323'>‼️</tg-emoji> "
    "Точного совпадения <b>по имени</b> нет — показаны люди с такой фамилией.</blockquote>"
)
TEACHER_FIRST_FIVE_NOTE = (
    "<blockquote><tg-emoji emoji-id='5397782960512444700'>📌</tg-emoji> "
    "Показаны <b>первые 5</b>. Уточните запрос, если это не то...</blockquote>"
)
TEACHER_PROFILE_LINK = "<a href='{url}'>Профиль на сайте</a>"
