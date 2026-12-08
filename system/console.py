import logging
from contextvars import ContextVar

SUPPRESS_UPDATE_LOG: ContextVar[bool] = ContextVar(
    "suppress_update_log", default=False
)


class DropGroupUpdateLogsFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        return not (
            record.name == "aiogram.event"
            and record.levelno == logging.INFO
            and SUPPRESS_UPDATE_LOG.get()
        )


class StatsFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        return True


class ColorFormatter(logging.Formatter):
    def __init__(self) -> None:
        super().__init__(
            "%(asctime)s %(levelname)-7s %(name)s: %(message)s",
            datefmt="%H:%M:%S",
        )


async def play_intro() -> None:
    return None


async def play_banner(bot_info=None, extras=None) -> int:
    username = getattr(bot_info, "username", None)
    print(f"Бот @{username} запущен." if username else "Бот запущен.")
    for label, value in extras or []:
        print(f"  {label}: {value}")
    return 0


class StatusBar:
    def start(self, printed_lines: int = 0) -> None:
        return None

    async def stop(self) -> None:
        return None


def print_goodbye() -> None:
    print("Бот остановлен.")
