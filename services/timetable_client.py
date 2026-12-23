import asyncio
import json
import logging
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from time import monotonic

import aiohttp

from data.bells.texts import PAIRS
from data.timetable import FIST_PROGRAMS, TEACHER_PLACEHOLDERS
from services.reputation import now
from system import config

SITE = "https://time.ulstu.ru"
CACHE = Path(__file__).resolve().parents[1] / "state" / "timetable.json"


def monday(day: date) -> date:
    return day - timedelta(days=day.weekday())


def teacher_names(items: list[str]) -> list[str]:
    return sorted({
        name for name in items if name.strip() and name not in TEACHER_PLACEHOLDERS
        and not re.search(r"(?:[РС].){3}|\ufffd", name)
    })


def parse_weeks(payload: dict, first_week: date) -> dict:
    days = {}
    for index, week in payload["weeks"].items():
        start = first_week + timedelta(weeks=int(index))
        if {day["day"] for day in week["days"]} != set(range(7)):
            raise ValueError
        for day in week["days"]:
            key = (start + timedelta(days=day["day"])).isoformat()
            if len(day["lessons"]) != len(PAIRS):
                raise ValueError
            days[key] = []
            for number, slot in enumerate(day["lessons"], 1):
                for item in slot:
                    fields = [item[k] or "" for k in ("nameOfLesson", "teacher", "room", "group")]
                    if not all(isinstance(value, str) for value in fields):
                        raise ValueError
                    days[key].append([number, *fields])
    return days


def _save(snapshot: dict) -> None:
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    temp = CACHE.with_suffix(".json.tmp")
    temp.write_text(json.dumps(snapshot, ensure_ascii=False), encoding="utf-8")
    temp.replace(CACHE)


class Timetable:
    def __init__(self):
        self.snapshot = {}
        self._session = None
        self._login_lock = asyncio.Lock()
        self._retry = 0
        self._teacher_limit = asyncio.Semaphore(3)
        self._teacher_locks = {}
        self._teachers = {}
        self.failed = False

    async def _login(self):
        if monotonic() < self._retry:
            raise ConnectionError
        self._retry = monotonic() + 900
        session = self._session
        async with session.get(SITE + "/teachers") as response:
            if str(response.url.origin()) == SITE:
                self._retry = 0
                return
            if str(response.url.origin()) != "https://lk.ulstu.ru" or response.url.path != "/":
                raise ConnectionError
            login_url = response.url
        credentials = {"login": config.LK_LOGIN, "password": config.LK_PASSWORD}
        async with session.post(login_url, data=credentials, allow_redirects=False) as response:
            if response.status not in (302, 303):
                raise ConnectionError
        async with session.get(SITE + "/teachers") as response:
            if str(response.url.origin()) != SITE:
                raise ConnectionError
        self._retry = 0

    async def _get(self, path: str, **params):
        async with self._login_lock:
            if self._session is None:
                self._session = aiohttp.ClientSession(
                    timeout=aiohttp.ClientTimeout(total=15), raise_for_status=True,
                )
            if self._retry or not self._session.cookie_jar:
                await self._login()
        for attempt in range(2):
            async with self._session.get(
                f"{SITE}/api/1.0/{path}", params=params, allow_redirects=False,
            ) as response:
                if response.status == 200 and response.content_type == "application/json":
                    data = await response.json()
                    if data.get("error") or data["response"] is None:
                        raise ValueError
                    return data["response"]
            if not attempt:
                async with self._login_lock:
                    await self._login()
        raise ConnectionError

    async def _first_week(self, start: date) -> date:
        week = await self._get("current-week")
        if not isinstance(week, int) or not 1 <= week <= 53:
            raise ValueError
        return start - timedelta(weeks=week - 1)

    async def refresh(self) -> None:
        stamp = now()
        start = monday(stamp.date())
        version = (await self._get("last-version"))["id"]
        if self.snapshot.get("version") == version and self.snapshot.get("monday") == start.isoformat():
            return
        first = await self._first_week(start)
        groups = sorted(
            g for g in await self._get("groups")
            if g.partition("-")[0] in FIST_PROGRAMS and re.fullmatch(r"\w+-\d+", g)
        )
        teachers = teacher_names(await self._get("teachers"))
        if not groups or not teachers:
            raise ValueError
        schedules = {}
        for group in groups:
            payload = await self._get("timetable", filter=group)
            schedules[group] = parse_weeks(payload, first)
            await asyncio.sleep(0.2)
        if (
            not any(schedules.values())
            or (await self._get("last-version"))["id"] != version
            or monday(now().date()) != start
        ):
            raise ValueError
        snapshot = {
            "version": version, "updated": stamp.isoformat(), "monday": start.isoformat(),
            "teachers": teachers, "groups": schedules,
        }
        await asyncio.to_thread(_save, snapshot)
        self.snapshot = snapshot
        self._teachers.clear()

    async def run(self) -> None:
        try:
            snapshot = json.loads(await asyncio.to_thread(CACHE.read_text, encoding="utf-8"))
            groups = snapshot["groups"]
            if (
                isinstance(groups, dict) and groups and isinstance(snapshot["teachers"], list)
                and snapshot["teachers"] and all(g.partition("-")[0] in FIST_PROGRAMS for g in groups)
            ):
                date.fromisoformat(snapshot["monday"])
                datetime.fromisoformat(snapshot["updated"])
                self.snapshot = snapshot
        except (ValueError, OSError, KeyError, TypeError):
            pass
        if not config.LK_LOGIN or not config.LK_PASSWORD:
            self.failed = True
            logging.warning("Расписание: не настроен вход в ЛК")
            return
        try:
            while True:
                try:
                    await self.refresh()
                    self.failed = False
                    stamp = now()
                    next_week = monday(stamp.date()) + timedelta(weeks=1)
                    boundary = datetime.combine(next_week, datetime.min.time(), stamp.tzinfo)
                    delay = min(6 * 3600, (boundary - stamp).total_seconds() + 60)
                except Exception as error:
                    self.failed = True
                    logging.warning("Расписание: ошибка обновления (%s)", type(error).__name__)
                    delay = 1800
                await asyncio.sleep(delay)
        finally:
            if self._session:
                await self._session.close()

    async def schedule(self, name: str) -> dict | None:
        if name in self.snapshot.get("groups", {}):
            return self.snapshot["groups"][name]
        if name not in self.snapshot.get("teachers", ()) or not config.LK_LOGIN or not config.LK_PASSWORD:
            return None
        async with self._teacher_locks.setdefault(name, asyncio.Lock()):
            start = monday(now().date())
            if name in self._teachers and self._teachers[name][0] == start:
                return self._teachers[name][1]
            try:
                async with self._teacher_limit:
                    first = await self._first_week(start)
                    data = parse_weeks(await self._get("timetable", filter=name), first)
                self._teachers[name] = start, data
                return data
            except Exception as error:
                logging.warning("Расписание: ошибка загрузки преподавателя (%s)", type(error).__name__)
                return None


timetable = Timetable()
