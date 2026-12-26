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
    from services import reminders as s, reputation, keyboards, study_reminders as study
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
        self.enterContext(patch.object(ui, "edit_text_menu", sent))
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
        await check("holidays", "home")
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

    def test_legacy_entities(self):
        db = sqlite3.connect(self.path)
        with db:
            db.executescript("""CREATE TABLE reminders(
            user_id INTEGER NOT NULL,id TEXT NOT NULL,body TEXT NOT NULL,period INTEGER NOT NULL,
            due INTEGER NOT NULL,ready INTEGER NOT NULL,status TEXT DEFAULT 'active',
            attempts INTEGER DEFAULT 0,version INTEGER DEFAULT 1,PRIMARY KEY(user_id,id));
            INSERT INTO reminders(user_id,id,body,period,due,ready) VALUES(1,'old','<b>',0,123,123);""")
        db.close()
        for _ in range(2):
            row = s.personal(1, "old")
            self.assertEqual(row["entities"], "[]")
            self.assertIn("&lt;b&gt;", s.detail(row))
            storage.close_db()

    def test_formats(self):
        for value in ("2028.02.29", "29.02.2028"):
            self.assertEqual(s.parse_date(value).isoformat(), "2028-02-29")
        for value in (
            "2026.12.23",
            "2027.02.29",
            "2027.13.01",
            "12.01.202",
            "2027.1.01",
        ):
            self.assertIsNone(s.parse_date(value))
        for value in (
            "24:01",
            "12:60:00",
            "12:01:60",
            "2:00:00",
            "00:00:0",
            "00:00:00:01",
        ):
            self.assertFalse(s.valid_clock(value))
        self.assertEqual(s.timestamp(self.now.date(), "09:00:15"), self.due + 15)
        self.assertTrue(s.valid_clock("23:59:59"))

    def step(self, draft, action=None, value=None, entities=None):
        if action:
            self.assertIn(action, self.actions)
            result = ui.act(1, draft, action)
        elif value is not None:
            result = ui.input_value(draft, value, 1, entities)
        else:
            result = None
        if draft["screen"] in s.WIZARD:
            s.remember(1, draft)
        opts = {}
        self.text = s.render(1, draft, opts)
        from data.reminders.study import BACK

        back = (t.BACK | BACK)[draft["history"][-1]] if draft["history"] else None
        self.rows = keyboards.get_reminders_keyboard(
            draft["screen"], "a" * 16, back=back, **opts
        ).inline_keyboard
        self.actions = {
            b.callback_data.split(":")[-1] for row in self.rows for b in row
        }
        self.assertEqual(self.rows[-1][-1].icon_custom_emoji_id, emoji.ICON_TOOLS)
        if back:
            self.assertEqual(self.rows[-1][0].text, back)
        for row in self.rows:
            for btn in row:
                self.assertLessEqual(len(btn.callback_data.encode()), 64)
        return result

    async def test_draft_calendar_rich_text(self):
        from aiogram.types import MessageEntity

        d = ui.home()
        self.step(d)
        self.step(d, "add")
        entities = [
            MessageEntity(
                type="custom_emoji",
                offset=0,
                length=2,
                custom_emoji_id=emoji.ICON_REMINDERS,
            ),
            MessageEntity(type="bold", offset=3, length=4),
            MessageEntity(type="italic", offset=3, length=2),
        ]
        self.step(d, value="🔔 Сдел\n<a>", entities=entities)
        self.assertEqual(
            [[b.text for b in row] for row in self.rows[:2]],
            [["Сегодня", "Завтра"], ["Выбор года"]],
        )
        self.step(d, "back")
        self.assertIn("<b><i>Сд</i>ел</b>", self.text)
        self.step(d, "keep")
        self.step(d, "years")
        self.step(d, "y2026")
        self.assertNotIn("m11", self.actions)
        self.step(d, "m12")
        self.assertNotIn("d23", self.actions)
        self.step(d, "back")
        self.step(d, "back")
        self.step(d, "y2028")
        self.step(d, "m2")
        self.assertNotIn("d30", self.actions)
        self.step(d, "d29")
        self.assertEqual(len([k for k in self.actions if k.startswith("hour")]), 24)
        self.assertEqual(self.step(d, value="09:30:60"), "clock")
        self.step(d, value="09:30:15")
        self.assertFalse(
            any(
                b.icon_custom_emoji_id or "✓" in b.text
                for row in self.rows[:-1]
                for b in row
            )
        )
        self.step(d, "period14")
        preview = self.text
        self.assertIn(
            "<blockquote><tg-emoji emoji-id='"
            + emoji.ICON_REMINDERS
            + "'>🔔</tg-emoji> <b><i>Сд</i>ел</b>\n&lt;a&gt;</blockquote>",
            preview,
        )
        self.assertIn("29.02.2028 в 09:30:15", preview)
        self.step(d, "cancel")
        self.assertFalse(s.personal(1))
        storage.close_db()
        self.assertIsNone(s.load_draft(2))
        d = ui.home()
        self.step(d)
        self.step(d, "resume")
        self.assertEqual(preview, self.text)
        self.assertEqual(self.step(d, "save"), "saved")
        self.assertIsNone(s.load_draft(1))
        item = s.personal(1)[0]
        self.now = s.local(item["due"])
        await s.dispatch(self.bot)
        self.assertIn("<b><i>Сд</i>ел</b>", self.bot.send_message.call_args.args[1])
        self.assertEqual(s.personal(1)[0]["due"], item["due"] + 14 * s.DAY)

    def test_entities_and_edit(self):
        import json

        body = "😀 abc"
        for kind, tag in (
            ("underline", "u"),
            ("strikethrough", "s"),
            ("spoiler", "tg-spoiler"),
            ("code", "code"),
            ("pre", "pre"),
            ("blockquote", "blockquote"),
        ):
            entities = json.dumps([dict(type=kind, offset=3, length=3)])
            self.assertEqual(s.formatted(body, entities), f"😀 <{tag}>abc</{tag}>")
        link = json.dumps(
            [
                dict(
                    type="text_link",
                    url='https://ulstu.ru/?a="&b=2',
                    offset=3,
                    length=3,
                )
            ]
        )
        self.assertIn("&quot;&amp;", s.formatted(body, link))
        self.assertEqual(
            s.formatted("<a>", '[{"type":"unknown","offset":0,"length":3}]'),
            "&lt;a&gt;",
        )
        s.save(1, "a", body, self.due, 0, entities=link)
        d = ui.home()
        for action in (
            None,
            "list",
            "item0",
            "edit_repeat",
            "period14",
            "save",
            "item0",
            "edit_text",
        ):
            self.step(d, action)
        self.assertIn("<a href=", self.text)
        self.step(d, value="<changed>")
        self.step(d, "cancel")
        self.assertEqual(s.personal(1)[0]["body"], body)
        self.step(d, "resume")
        self.step(d, "save")
        self.assertEqual(s.personal(1)[0]["entities"], "[]")
        self.assertEqual(s.personal(1)[0]["period"], 14)
        self.step(d, "add")
        self.step(d, value="discard")
        self.step(d, "cancel")
        self.step(d, "drop")
        self.step(d, "back")
        self.assertTrue(s.load_draft(1))
        self.step(d, "drop")
        self.step(d, "discard")
        self.assertIsNone(s.load_draft(1))

    async def test_fortnight_year(self):
        self.save(period=14)
        self.tick(1800)
        storage.close_db()
        await s.dispatch(self.bot)
        self.assertEqual(s.when(s.personal(1)[0]["due"]), "07.01.2027 в 09:00")

    async def test_holiday_in_place(self):
        from aiogram.exceptions import TelegramBadRequest

        state = FSMContext(
            storage=MemoryStorage(), key=StorageKey(bot_id=10, chat_id=1, user_id=1)
        )
        msg = self.callback("tool_reminders").message
        edit = self.enterContext(
            patch.object(Message, "edit_text", new_callable=AsyncMock)
        )
        send = self.enterContext(
            patch.object(ui, "send_text_menu", new_callable=AsyncMock)
        )
        self.enterContext(patch.object(ui, "safe_answer", new_callable=AsyncMock))
        await ui.show(msg, state, ui.home())

        async def click(action):
            data = await state.get_data()
            key = next(k for k in data["allowed"] if k.endswith(":" + action))
            await ui.process(self.callback(key), state)
            return key

        await click("holidays")
        await click("lead7")
        self.assertEqual(s.settings(1)["lead"], 7)
        await click("holiday_time")
        await click("hour12")
        self.assertEqual(s.settings(1)["clock"], "12:00")
        key = await click("enable")
        self.assertEqual(s.settings(1)["status"], "active")
        rows = edit.call_args.kwargs["reply_markup"].inline_keyboard
        self.assertNotIn("Сохранить", [b.text for row in rows for b in row])
        self.assertEqual(
            [
                b.text
                for row in rows
                for b in row
                if b.icon_custom_emoji_id == emoji.ICON_CURRENT_FLOOR
            ],
            ["За 7 дней"],
        )
        await ui.process(self.callback(key), state)
        edit.side_effect = TelegramBadRequest(
            method=self.method, message="message is not modified"
        )
        await click("disable")
        self.assertEqual((await state.get_data())["screen"], "holidays")
        self.assertEqual(s.settings(1)["status"], "off")
        send.assert_awaited_once()
        self.assertEqual(edit.await_count, 6)

    def snapshot(self, days, version=1, failed=False):
        self.enterContext(
            patch.object(
                study.timetable,
                "snapshot",
                {
                    "version": version,
                    "monday": "2026-12-21",
                    "groups": {"ПИбд-12": days, "ПИбд-11": {}},
                },
            )
        )
        self.enterContext(patch.object(study.timetable, "failed", failed))

    async def test_study_search_and_task(self):
        day = self.now.date().isoformat()
        self.snapshot({day: [[2, "Мат. анализ", "Иванов И И", "101", "ПИбд-12"]]})
        storage.favorite_groups[1] = "ПИбд-11"
        d = ui.home()
        for a in (None, "study", "s_groups"):
            self.step(d, a)
        self.assertIn("s_fav", self.actions)
        self.step(d, value="ПИ12")
        self.step(d, "s_item0")
        self.assertEqual(study.settings(1)["group"], "ПИбд-12")
        self.assertEqual(storage.favorite_groups[1], "ПИбд-11")
        self.assertFalse(study.settings(2)["group"])
        for a in ("s_toggle", "s_pairs", "s_toggle", "s_lead10"):
            self.step(d, a)
        self.assertEqual(self.step(d, value="-5"), "minutes")
        self.step(d, value="17")
        self.assertEqual(study.settings(1)["lead"], 17)
        for a in ("back", "s_summary", "s_toggle", "s_clock"):
            self.step(d, a)
        self.step(d, value="09:00:15")
        self.assertEqual(study.settings(1)["clock"], "09:00:15")
        for a in ("back", "s_deadlines", "s_new"):
            self.step(d, a)
        self.step(d, value="Лаба <3>")
        self.step(d, "s_item0")
        self.step(d, "today")
        self.step(d, value="10:01:00")
        self.step(d, "s_before60")
        self.step(d, "cancel")
        self.step(d, "resume")
        self.assertIn("Мат. анализ", self.text)
        self.step(d, "s_save")
        self.assertFalse(s.personal(1))
        self.assertEqual(len(study.deadlines(1)), 1)
        self.assertFalse(study.deadlines(2))
        self.tick(75)
        await s.dispatch(self.bot)
        self.assertIn("Лаба &lt;3&gt;", self.bot.send_message.call_args.args[1])
        storage.close_db()
        self.tick(45)
        await s.dispatch(self.bot)
        self.assertEqual(self.bot.send_message.await_count, 2)
        for a in ("s_item0", "s_remove", "s_confirm"):
            self.step(d, a)
        self.assertFalse(study.deadlines(1))

    async def test_parallel_slots_and_summary(self):
        day = self.now.date().isoformat()
        first = [2, "Практика", "Иванов И И", "А<1>", "1 п/г"]
        second = [2, "Лекция", "Петров П П", "Б", "2 п/г"]
        self.snapshot({day: [first, second, first, [4, "Физика", "", "В", ""]]})
        study.change(
            1,
            group="ПИбд-12",
            enabled=True,
            pairs=True,
            lead=60,
            summary=True,
            clock="09:00:15",
        )
        self.tick()
        await asyncio.gather(s.dispatch(self.bot), s.dispatch(self.bot))
        self.bot.send_message.assert_awaited_once()
        body = self.bot.send_message.call_args.args[1]
        for part in ("1 п/г", "2 п/г", "Иванов", "А&lt;1&gt;", "10:00"):
            self.assertIn(part, body)
        self.assertEqual(body.count("Практика"), 1)
        self.tick(15)
        await s.dispatch(self.bot)
        self.assertIn("Окно", self.bot.send_message.call_args.args[1])
        storage.close_db()
        study.change(1, lead=30)
        self.tick(1800)
        await s.dispatch(self.bot)
        self.assertEqual(self.bot.send_message.await_count, 2)
        study.change(1, enabled=False)
        self.tick(3 * 3600)
        await s.dispatch(self.bot)
        self.assertEqual(self.bot.send_message.await_count, 2)

    async def test_changes_on_publication(self):
        day = self.now.date().isoformat()
        first = [2, "Алгебра", "Иванов", "А", ""]
        second = [3, "Языки", "", "Б", ""]
        self.snapshot({day: [first, second]})
        study.change(1, enabled=True, changes=True, group="ПИбд-12")
        await s.dispatch(self.bot)
        self.snapshot({day: []}, 2, True)
        await s.dispatch(self.bot)
        self.snapshot({}, 3)
        await s.dispatch(self.bot)
        self.bot.send_message.assert_not_called()
        changed = [
            [2, "Алгебра", "Сидоров", "В", ""],
            [5, "Языки", "", "Б", ""],
            [6, "Новая", "", "Г", ""],
        ]
        self.snapshot({day: changed}, 4)
        await s.dispatch(self.bot)
        self.assertEqual(self.bot.send_message.await_count, 3)
        messages = " ".join(c.args[1] for c in self.bot.send_message.await_args_list)
        for part in ("Изменилось", "Сидоров", "Иванов", "Перенос", "Добавили"):
            self.assertIn(part, messages)
        storage.close_db()
        self.snapshot({day: changed[::-1]}, 5)
        await s.dispatch(self.bot)
        self.assertEqual(self.bot.send_message.await_count, 3)
        self.snapshot({day: changed[1:]}, 6)
        await s.dispatch(self.bot)
        self.assertIn("отменили", self.bot.send_message.call_args.args[1])
        study.change(1, changes=False)
        self.snapshot({day: []}, 7)
        await s.dispatch(self.bot)
        study.change(1, changes=True)
        await s.dispatch(self.bot)
        self.assertEqual(self.bot.send_message.await_count, 4)

    async def test_schedule_recalculation(self):
        day = self.now.date().isoformat()
        self.snapshot({day: [[2, "Старая", "", "", ""]]})
        study.change(1, enabled=True, pairs=True, lead=60, group="ПИбд-12")
        self.snapshot({day: [[3, "Новая", "", "", ""]]}, 2)
        self.tick()
        await s.dispatch(self.bot)
        self.bot.send_message.assert_not_called()
        self.tick(90 * 60)
        await s.dispatch(self.bot)
        self.assertIn("Новая", self.bot.send_message.call_args.args[1])

    async def test_empty_day_and_new_week(self):
        self.snapshot({"2026-12-24": [], "2026-12-25": []})
        study.change(
            1, enabled=True, group="ПИбд-12", summary=True, clock="09:00", pairs=True
        )
        self.tick()
        await s.dispatch(self.bot)
        self.bot.send_message.assert_not_called()
        study.change(1, empty=True, clock="10:00")
        self.tick(3600)
        await s.dispatch(self.bot)
        self.assertIn("пар нет", self.bot.send_message.call_args.args[1])
        self.snapshot({"2026-12-28": [[1, "Экзамен", "", "", ""]]}, 2)
        study.timetable.snapshot["monday"] = "2026-12-28"
        self.now = datetime(2026, 12, 28, 8, 15, tzinfo=self.now.tzinfo)
        await s.dispatch(self.bot)
        self.assertIn("Экзамен", self.bot.send_message.call_args.args[1])

    async def test_fallback_markup_and_seconds(self):
        from aiogram.exceptions import TelegramBadRequest

        self.assertEqual(
            s.save(
                1,
                "key",
                "<b>",
                self.due + 15,
                0,
                entities='[{"type":"bold","offset":0,"length":3}]',
            ),
            "saved",
        )
        self.tick(70)
        self.assertEqual(await s.dispatch(self.bot), 5)
        self.bot.send_message.assert_not_called()
        self.tick(5)
        self.bot.send_message.side_effect = [
            TelegramBadRequest(method=self.method, message="can't parse entities"),
            None,
        ]
        await s.dispatch(self.bot)
        self.assertIn(
            "<b>&lt;b&gt;</b>", self.bot.send_message.await_args_list[0].args[1]
        )
        self.assertNotIn(
            "<b>&lt;b&gt;</b>", self.bot.send_message.await_args_list[1].args[1]
        )
        self.assertFalse(s.personal(1))

    async def test_holiday_seconds(self):
        d = ui.home()
        for a in (None, "holidays", "lead7", "holiday_time"):
            self.step(d, a)
        self.step(d, value="09:30:15")
        self.assertEqual(s.settings(1)["clock"], "09:30:15")
        self.step(d, "enable")
        self.assertEqual(s.when(s.settings(1)["due"]), "25.12.2026 в 09:30:15")
        self.now = s.local(s.settings(1)["due"])
        await s.dispatch(self.bot)
        self.step(d, "disable")
        self.assertEqual(s.settings(1)["status"], "off")

    async def test_study_retry_and_disable(self):
        self.snapshot({"2026-12-24": [[2, "Предмет", "Иванов", "А", ""]]})
        study.change(1, group="ПИбд-12", enabled=True, pairs=True, lead=60)
        self.tick()
        self.bot.send_message.side_effect = [
            TelegramNetworkError(method=self.method, message="offline"),
            None,
        ]
        await s.dispatch(self.bot)
        storage.close_db()
        self.tick(15)
        await s.dispatch(self.bot)
        self.bot.send_message.assert_awaited_once()
        study.change(1, pairs=False)
        self.tick(30)
        await s.dispatch(self.bot)
        self.bot.send_message.assert_awaited_once()
        self.assertTrue(study.settings(1)["enabled"])

    async def test_task_without_schedule(self):
        self.snapshot({}, failed=True)
        study.change(2, enabled=True)
        draft = dict(key="key", title="Зачёт", subject="", due=self.due, lead=0)
        self.assertEqual(study.save_task(2, draft), "task")
        self.assertEqual(study.save_task(2, draft), "stale")
        self.assertEqual(study.delete_task(1, "key"), "stale")
        self.assertEqual(len(study.deadlines(2)), 1)
        self.tick()
        await s.dispatch(self.bot)
        storage.close_db()
        await s.dispatch(self.bot)
        self.bot.send_message.assert_awaited_once()
        self.assertEqual(self.bot.send_message.call_args.args[0], 2)

    async def test_draft_on_command_and_validation(self):
        state = FSMContext(
            storage=MemoryStorage(), key=StorageKey(bot_id=10, chat_id=1, user_id=1)
        )
        send = self.enterContext(
            patch.object(ui, "send_text_menu", new_callable=AsyncMock)
        )
        self.enterContext(patch.object(ui, "safe_delete", new_callable=AsyncMock))
        self.enterContext(patch.object(ui, "safe_answer", new_callable=AsyncMock))
        msg = self.callback("test").message
        d = ui.home()
        ui.act(1, d, "add")
        await ui.show(msg, state, d)
        for value in ("<hello>", "2026.99.99"):
            await ui.receive(msg.model_copy(update={"text": value}), state)
        self.assertIn("5447644880824181073", send.call_args.args[1])
        self.assertIn("<b>Ошибка</b>", send.call_args.args[1])
        await main.ExitAnonOnCommandMiddleware()(
            AsyncMock(), Mock(text="/start"), {"state": state}
        )
        self.assertIsNone(await state.get_state())
        self.assertEqual(s.load_draft(1)["body"], "<hello>")
        self.assertEqual(s.load_draft(1)["screen"], "date")

    async def test_midnight_deadline(self):
        self.snapshot({}, failed=True)
        study.change(1, enabled=True)
        due = s.timestamp(self.now.date() + timedelta(days=1), "00:00")
        self.assertEqual(
            study.save_task(
                1, dict(key="midnight", title="Курсовая", subject="", due=due, lead=0)
            ),
            "task",
        )
        self.now = s.local(due)
        await s.dispatch(self.bot)
        self.bot.send_message.assert_awaited_once()
        self.assertIn("Курсовая", self.bot.send_message.call_args.args[1])
