import asyncio
import os
import threading
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

from aiogram.exceptions import (
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramRetryAfter,
    TelegramServerError,
)
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.methods import SendMessage
from aiogram.types import CallbackQuery, Chat, Message, User

exists = Path.exists
is_file = Path.is_file
with (
    patch.dict(os.environ, {"ADMIN_GROUP_ID": "-100"}, clear=True),
    patch.object(Path, "exists", lambda p: p.name != "bot_state.db" and exists(p)),
    patch.object(Path, "is_file", lambda p: p.name != ".env" and is_file(p)),
    patch("sqlite3.connect", side_effect=AssertionError("Unexpected database access")),
):
    from system import main
    from state import db as database, storage
    from services import reminders as s, reputation, keyboards
    from handlers.logic import reminders as ui
    from data import emoji
    from data.reminders import texts as t


class RemindersTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "test.db"
        self.enterContext(patch.object(storage, "DB_PATH", self.path))
        self.enterContext(patch.object(storage, "_local", threading.local()))
        self.addCleanup(storage.close_db)
        self.now = datetime(2026, 12, 24, 8, 59, tzinfo=reputation.SAMARA_TZ)
        self.enterContext(patch.object(reputation, "now", side_effect=lambda: self.now))
        self.due = int(self.now.timestamp()) + 60
        self.bot = Mock(send_message=AsyncMock())
        self.method = SendMessage(chat_id=1, text="test")

    def tick(self, seconds=60):
        self.now += timedelta(seconds=seconds)

    def save(self, key="a", period=0):
        self.assertEqual(s.save(1, key, "<b>&", self.due, period), "saved")

    def enable(self, lead=7, clock="09:00"):
        event = s.upcoming(1, lead, clock, self.now)
        self.assertTrue(s.configure(1, lead, clock, s.settings(1)["version"], event))
        return event

    def test_migration(self):
        legacy = self.path.with_name("old.db")
        with sqlite3.connect(legacy) as db:
            db.executescript("""CREATE TABLE bot_kv(namespace TEXT NOT NULL,key INTEGER NOT NULL,
            value TEXT NOT NULL DEFAULT '', PRIMARY KEY(namespace,key));
            INSERT INTO bot_kv VALUES('old',1,'42');""")
        db.close()
        with (
            patch.object(database, "LEGACY_PATH", legacy),
            patch.object(database, "DB_PATH", self.path),
        ):
            database._migrate()
        self.assertTrue(self.path.is_file())
        for _ in range(2):
            self.assertEqual(storage.SQLiteDict("old")[1], 42)
            self.assertEqual(s.personal(1), [])
            storage.close_db()

    def test_limits_and_ownership(self):
        self.assertEqual(s.save(1, "a", " ", self.due, 0), "invalid")
        self.assertEqual(s.save(1, "a", "x" * 301, self.due, 0), "invalid")
        self.assertEqual(s.save(1, "a", "x", self.due - 60, 0), "past")
        self.save()
        self.assertEqual(s.save(1, "a", "x", self.due, 0), "stale")
        self.assertIsNone(s.personal(2, "a"))
        self.assertFalse(s.remove(2, "a", 1))
        self.assertEqual(s.save(2, "a", "x", self.due, 0, 1), "stale")
        self.assertEqual(s.save(1, "a", "x" * 300, self.due + 1, 7, 1), "saved")
        self.assertFalse(s.remove(1, "a", 1))
        self.assertTrue(s.remove(1, "a", 2))
        self.enable()
        for n in range(50):
            self.save(str(n))
        self.assertEqual(s.save(1, "over", "x", self.due, 0), "limit")
        self.assertEqual(s.save(2, "over", "x", self.due, 0), "saved")

    def test_concurrent_save(self):
        storage._get_connection()

        def create(n):
            try:
                return s.save(1, "a", "hello", self.due, 0)
            finally:
                storage.close_db()

        with ThreadPoolExecutor(4) as pool:
            self.assertEqual(list(pool.map(create, range(8))).count("saved"), 1)

    async def test_restart_parallel_and_escape(self):
        self.save()
        await s.dispatch(self.bot)
        self.bot.send_message.assert_not_called()
        storage.close_db()
        self.tick()

        async def send(*args, **kwargs):
            self.assertFalse(storage._get_connection().in_transaction)
            await asyncio.sleep(0)

        self.bot.send_message.side_effect = send
        await asyncio.gather(s.dispatch(self.bot), s.dispatch(self.bot))
        storage.close_db()
        await s.dispatch(self.bot)
        self.bot.send_message.assert_awaited_once()
        self.assertIn("&lt;b&gt;&amp;", self.bot.send_message.call_args.args[1])
        self.assertFalse(s.personal(1))

    async def test_repeats_and_expiry(self):
        self.save("once")
        self.save("daily", 1)
        self.save("weekly", 7)
        self.tick(8 * s.DAY + 100)
        await s.dispatch(self.bot)
        self.bot.send_message.assert_not_called()
        self.assertEqual(
            [r["due"] for r in s.personal(1)],
            [self.due + 9 * s.DAY, self.due + 14 * s.DAY],
        )
        self.tick(s.DAY + 500)
        await s.dispatch(self.bot)
        self.assertIn(t.DELAY, self.bot.send_message.call_args.args[1])
        self.assertEqual(s.personal(1, "daily")["due"], self.due + 10 * s.DAY)

    async def test_interrupted_send(self):
        self.save()
        self.tick()
        started = asyncio.Event()

        async def wait(*args, **kwargs):
            started.set()
            await asyncio.Future()

        self.bot.send_message.side_effect = wait
        task = asyncio.create_task(s.run(self.bot))
        await asyncio.wait_for(started.wait(), 2)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        storage.close_db()
        self.tick(s.LEASE)
        await s.dispatch(self.bot)
        self.bot.send_message.assert_awaited_once()
        self.assertFalse(s.personal(1))

    async def test_retry_after(self):
        self.save()
        self.tick()
        self.bot.send_message.side_effect = [
            TelegramRetryAfter(method=self.method, message="busy", retry_after=40),
            None,
        ]
        self.assertEqual(await s.dispatch(self.bot), 41)
        self.tick(40)
        await s.dispatch(self.bot)
        self.bot.send_message.assert_awaited_once()
        self.tick(1)
        await s.dispatch(self.bot)
        self.assertEqual(self.bot.send_message.await_count, 2)
        self.assertFalse(s.personal(1))

    async def test_limited_retries(self):
        self.save()
        self.tick()
        self.bot.send_message.side_effect = [
            exc(method=self.method, message="temporary")
            for exc in (TelegramNetworkError, TelegramServerError) * 2
        ]
        for delay in (30, 60, 120, 240):
            await s.dispatch(self.bot)
            self.tick(delay)
        self.assertFalse(s.personal(1))
        self.assertEqual(self.bot.send_message.await_count, 4)

    async def test_permanent_and_timeout(self):
        for key in ("a", "b", "c"):
            self.save(key)
        self.tick()
        self.bot.send_message.side_effect = [
            TelegramForbiddenError(method=self.method, message="blocked"),
            TimeoutError(),
            TelegramNetworkError(method=self.method, message="Request timeout error"),
        ]
        await s.dispatch(self.bot)
        self.assertFalse(s.personal(1))

    async def test_holidays(self):
        self.assertEqual(s.settings(1)["status"], "off")
        self.assertEqual(len(t.HOLIDAYS), 8)
        for lead in (0, 1, 3, 7):
            code, year, due = self.enable(lead, "10:10")
            self.assertEqual((code, year), ("new_year", 2027))
            self.assertEqual(
                s.local(due) + timedelta(days=lead),
                datetime(2027, 1, 1, 10, 10, tzinfo=self.now.tzinfo),
            )
        self.assertFalse(s.personal(1))
        self.now = s.local(due)
        await s.dispatch(self.bot)
        self.assertIn("Новый год", self.bot.send_message.call_args.args[1])
        storage.close_db()
        self.assertEqual(self.enable(0)[0], "christmas")
        self.assertFalse(s.configure(1, 1, "09:00", 1, None))
        self.assertTrue(s.configure(1, 1, "09:00", s.settings(1)["version"], None))
        self.tick(14 * s.DAY)
        await s.dispatch(self.bot)
        self.bot.send_message.assert_awaited_once()

    async def test_skip_past_holiday(self):
        self.enable()
        self.tick(9 * s.DAY)
        await s.dispatch(self.bot)
        self.bot.send_message.assert_not_called()
        self.assertEqual(s.settings(1)["code"], "defender")

    async def test_today_holiday(self):
        self.now = s.local(self.enable(0)[2])
        await s.dispatch(self.bot)
        self.assertIn(t.TODAY, self.bot.send_message.call_args.args[1])
        storage.close_db()
        await s.dispatch(self.bot)
        self.bot.send_message.assert_awaited_once()

    def callback(self, data, group=False):
        user = User(id=1, is_bot=False, first_name="test")
        message = Message(
            message_id=7,
            date=self.now,
            from_user=user,
            chat=Chat(id=-100 if group else 1, type="group" if group else "private"),
        )
        return CallbackQuery(
            id="1", from_user=user, chat_instance="1", message=message, data=data
        )

    async def test_wizard(self):
        state = FSMContext(
            storage=MemoryStorage(), key=StorageKey(bot_id=10, chat_id=1, user_id=1)
        )
        sent = self.enterContext(
            patch.object(ui, "send_text_menu", new_callable=AsyncMock)
        )
        answer = self.enterContext(
            patch.object(ui, "safe_answer", new_callable=AsyncMock)
        )
        self.enterContext(patch.object(ui, "safe_delete", new_callable=AsyncMock))

        async def press(action):
            data = await state.get_data()
            key = next(k for k in data["allowed"] if k.endswith(":" + action))
            await ui.process(self.callback(key), state)
            return key

        async def write(value):
            msg = self.callback("test").message.model_copy(update={"text": value})
            await ui.receive(msg, state)

        async def check(screen, back=None, error=False):
            data = await state.get_data()
            self.assertEqual(data["screen"], screen)
            rows = sent.call_args.args[2].inline_keyboard
            if error:
                self.assertEqual(rows[-1][0].callback_data, "menu_main")
            last = rows[-2 if error else -1]
            self.assertEqual(last[-1].icon_custom_emoji_id, emoji.ICON_TOOLS)
            self.assertEqual(len(last), 2 if back else 1)
            if back:
                self.assertEqual(last[0].text, t.BACK[back])
                self.assertEqual(
                    last[0].icon_custom_emoji_id,
                    emoji.ICON_REMINDERS if back == "home" else None,
                )
            for row in rows:
                for btn in row:
                    self.assertLessEqual(len(btn.callback_data.encode()), 64)

        await ui.start(self.callback("tool_reminders"), state)
        await check("home")
        await press("add")
        await check("text", "home")
        await write("  ")
        await check("text", "home", True)
        await write("<hello>")
        await check("date", "text")
        for value in ("31.02.2027", "23.12.2026", "1.1.2027"):
            await write(value)
            await check("date", "text", True)
        await press("today")
        for value in ("24:01", "08:59"):
            await write(value)
            await check("time", "date", True)
        await press("back")
        await write("31.12.2026")
        await write("11:45")
        await check("repeat", "time")
        await press("period7")
        await check("preview", "repeat")
        self.assertIn("&lt;hello&gt;", sent.call_args.args[1])
        save = await press("save")
        await ui.process(self.callback(save), state)
        self.assertEqual(answer.call_args.args[1], t.STALE)
        self.assertEqual(len(s.personal(1)), 1)
        await check("list", "home")
        await press("item0")
        await check("card", "list")
        await press("edit_text")
        await write("new")
        await press("save")
        await press("item0")
        await press("edit_date")
        await press("tomorrow")
        await press("hour12")
        await press("save")
        await press("item0")
        await press("edit_repeat")
        await press("period1")
        await press("save")
        item = s.personal(1)[0]
        self.assertEqual(
            (item["body"], item["period"], s.when(item["due"])),
            ("new", 1, "25.12.2026 в 12:00"),
        )
        await press("item0")
        await press("delete")
        await check("delete", "card")
        await press("cancel")
        await press("delete")
        await press("confirm")
        await press("add")
        await write("cancel me")
        await press("cancel")
        await check("list", "home")
        self.assertFalse(s.personal(1))
        await press("back")
        await press("holidays")
        await check("holidays", "home")
        await press("lead3")
        await press("holiday_time")
        await check("holiday_time", "holidays")
        await write("10:30")
        self.assertIn("29.12.2026 в 10:30", sent.call_args.args[1])
        self.assertEqual(s.settings(1)["status"], "off")
        await press("enable")
        await press("holidays")
        await press("disable")
        self.assertEqual(s.settings(1)["status"], "off")
        await state.clear()
        await ui.process(self.callback(save), state)
        self.assertIsNone(await state.get_state())

    async def test_filters_and_exit(self):
        state = FSMContext(
            storage=MemoryStorage(), key=StorageKey(bot_id=10, chat_id=1, user_id=1)
        )
        for handler, data in zip(
            ui.router.callback_query.handlers,
            ("tool_reminders", "rem:a:save"),
            strict=True,
        ):
            self.assertFalse((await handler.check(self.callback(data, True)))[0])
            self.assertTrue((await handler.check(self.callback(data)))[0])
        middleware = main.ClearStaleStateMiddleware()
        for data, keep in (
            ("rem:a:back", True),
            ("pairs:group", True),
            ("menu_tools", False),
            ("menu_main", False),
        ):
            await state.set_state(ui.Reminders.active)
            await middleware(AsyncMock(), self.callback(data), {"state": state})
            self.assertEqual(bool(await state.get_state()), keep)
        await state.set_state(ui.Reminders.active)
        await main.ExitAnonOnCommandMiddleware()(
            AsyncMock(), Mock(text="/start"), {"state": state}
        )
        self.assertIsNone(await state.get_state())

    def test_pagination(self):
        for n in reversed(range(7)):
            s.save(1, str(n), "text", self.due + n, 1)
        draft = ui.home()
        ui.act(1, draft, "list")
        for action, expected in ((None, "0"), ("next", "5"), ("prev", "0")):
            if action:
                ui.act(1, draft, action)
            s.render(1, draft, {})
            self.assertEqual(draft["keys"][0][0], expected)
        s.remove(1, "0", 1)
        self.assertEqual(ui.act(1, draft, "item0"), "stale")

    def test_tools(self):
        rows = keyboards.get_tools_menu().inline_keyboard
        self.assertEqual(
            [[b.text for b in row] for row in rows],
            [
                ["Навигация", "Погода"],
                ["Расписание", "Поиск преподавателя"],
                ["Напоминалки"],
                ["Цитата дня", "Случайный факт"],
                ["Назад в меню", "Стесняюсь спросить"],
            ],
        )
        self.assertEqual(rows[2][0].icon_custom_emoji_id, "5296297440268302111")

    async def test_holiday_recovery(self):
        self.now = s.local(self.enable()[2])
        self.assertIsNotNone(s.claim(s.HOLIDAY))
        storage.close_db()
        self.tick(s.LEASE)
        await s.dispatch(self.bot)
        self.bot.send_message.assert_not_called()
        self.assertEqual(self.enable(1)[0], "christmas")
        self.assertEqual(s.upcoming(2, 1, "09:00", self.now)[0], "new_year")

    async def test_disable_during_send(self):
        self.now = s.local(self.enable()[2])

        async def disable(*args, **kwargs):
            self.assertTrue(s.configure(1, 7, "09:00", s.settings(1)["version"], None))

        self.bot.send_message.side_effect = disable
        await s.dispatch(self.bot)
        self.assertEqual(s.settings(1)["status"], "off")
        self.assertEqual(self.enable(0)[0], "christmas")

    async def test_holiday_retry(self):
        self.now = s.local(self.enable()[2])
        self.bot.send_message.side_effect = [
            TelegramNetworkError(method=self.method, message="offline"),
            None,
        ]
        await s.dispatch(self.bot)
        storage.close_db()
        self.tick(30)
        await s.dispatch(self.bot)
        self.assertEqual(self.bot.send_message.await_count, 2)
        self.assertEqual(s.settings(1)["code"], "christmas")

    async def test_weekly_over_new_year(self):
        self.save(period=7)
        self.tick(7 * s.DAY + 60)
        await s.dispatch(self.bot)
        self.assertEqual(s.when(s.personal(1, "a")["due"]), "07.01.2027 в 09:00")
        self.now = s.local(s.personal(1, "a")["due"])
        await s.dispatch(self.bot)
        self.assertEqual(s.when(s.personal(1, "a")["due"]), "14.01.2027 в 09:00")
        self.bot.send_message.assert_awaited_once()
