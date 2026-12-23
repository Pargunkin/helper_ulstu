import os
from dataclasses import dataclass
from pathlib import Path


class ConfigurationError(ValueError):
    pass


@dataclass(frozen=True)
class Settings:
    bot_token: str
    admin_group_id: int


def load_dotenv(path: str | os.PathLike[str] | None = None) -> None:
    if path is None:
        path = Path(__file__).resolve().parent.parent / ".env"
    else:
        path = Path(path)

    if not path.is_file():
        return

    with path.open("r", encoding="utf-8-sig") as file:
        for raw_line in file:
            line = raw_line.strip()

            if not line or line.startswith("#"):
                continue

            if line.startswith("export "):
                line = line[len("export "):].lstrip()

            if "=" not in line:
                continue

            key, value = line.split("=", maxsplit=1)
            key = key.strip()
            value = value.strip()

            if not key:
                continue

            if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
                value = value[1:-1]
            else:
                value = value.split(" #", maxsplit=1)[0].rstrip()

            os.environ.setdefault(key, value)


load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip() or None
LK_LOGIN = os.getenv("LK_LOGIN", "").strip()
LK_PASSWORD = os.getenv("LK_PASSWORD", "")

_ADMIN_GROUP_ID_RAW = os.getenv("ADMIN_GROUP_ID", "").strip()
_ADMIN_GROUP_ID_ERROR: str | None = None

try:
    ADMIN_GROUP_ID = int(_ADMIN_GROUP_ID_RAW) if _ADMIN_GROUP_ID_RAW else None
except ValueError:
    ADMIN_GROUP_ID = None
    _ADMIN_GROUP_ID_ERROR = "ADMIN_GROUP_ID должен быть целым числом."

IMG_BANNER = "media/docs/banner.jpg"
IMG_ABOUT = "media/docs/about.jpg"
IMG_FAQ_EXAMPLE = "media/faq/example.jpg"
IMG_FAQ_LIST = "media/faq/list.jpg"
IMG_FAQ_PLACES_1 = "media/faq/places_1.jpg"
IMG_FAQ_PLACES_2 = "media/faq/places_2.jpg"
IMG_FAQ_PLACES_3 = "media/faq/places_3.jpg"
IMG_FAQ_WIFI_1 = "media/faq/wifi_1.jpg"
IMG_FAQ_WIFI_2 = "media/faq/wifi_2.jpg"
IMG_FAQ_WIFI_3 = "media/faq/wifi_3.jpg"
IMG_DOCS_MILITARY = "media/docs/military.jpg"
IMG_PASS_TUTORIAL = "media/docs/pass_tutorial_1.jpg"
MEDIA_PASS_APP = "media/docs/pass_tutorial_2.mp4"
MEDIA_PASS_ATM = "media/docs/pass_tutorial_3.mp4"
MEDIA_SITE_SCHEDULE = "media/docs/site_tutorial_1.mp4"
MEDIA_SITE_LABS = "media/docs/site_tutorial_2.mp4"
IMG_DEVELOPERS = "media/docs/team.jpg"

def validate_config() -> Settings:
    errors: list[str] = []

    if not BOT_TOKEN:
        errors.append("не задан BOT_TOKEN")

    if _ADMIN_GROUP_ID_ERROR:
        errors.append(_ADMIN_GROUP_ID_ERROR)
    elif ADMIN_GROUP_ID is None:
        errors.append("не задан ADMIN_GROUP_ID")
    elif ADMIN_GROUP_ID == 0:
        errors.append("ADMIN_GROUP_ID не может быть равен 0")

    if errors:
        details = "\n".join(f"  - {error}" for error in errors)
        raise ConfigurationError(
            "Не удалось запустить бота: проверьте настройки в .env "
            "или переменные окружения:\n"
            f"{details}"
        )

    return Settings(
        bot_token=BOT_TOKEN,
        admin_group_id=ADMIN_GROUP_ID,
    )
