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
    from services.keyboards.reminders import BACK, BACK_ICONS, AUTO_INTERVALS
    from services.keyboards.study_reminders import INTERVALS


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
        self.assertEqual(len(t.HOLIDAYS), 30)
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
        self.assertEqual(
            self.bot.send_message.call_args.kwargs["message_effect_id"],
            t.HOLIDAY_EFFECTS["new_year"],
        )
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
        self.assertEqual(s.settings(1)["code"], "baptism")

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
        alert = self.enterContext(
            patch.object(CallbackQuery, "answer", new_callable=AsyncMock)
        )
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
            last = rows[-1]
            self.assertEqual(
                last[-1 if back else 0].icon_custom_emoji_id, emoji.ICON_TOOLS
            )
            self.assertEqual(len(last), 2)
            if error:
                self.assertEqual(len(rows), 1)
                self.assertEqual(last[0].text, BACK[screen])
                self.assertTrue(
                    sent.call_args.args[1].startswith(
                        "<tg-emoji emoji-id='5447644880824181073'>⚠️</tg-emoji> "
                    )
                )
            elif back:
                self.assertEqual(last[0].text, BACK[back])
                self.assertEqual(
                    last[0].icon_custom_emoji_id,
                    BACK_ICONS.get(BACK[back]),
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
        await press("retry")
        await press("today")
        for value in ("24:01", "08:59"):
            await write(value)
            await check("time", "date", True)
        await press("retry")
        await press("back")
        await write("31.12.2026")
        await write("11:45")
        await check("repeat", "time")
        await press("period7")
        await check("preview", "repeat")
        self.assertIn("&lt;hello&gt;", sent.call_args.args[1])
        save = await press("save")
        alert.assert_awaited_once_with("Напоминание было успешно сохранено", show_alert=False)
        self.assertNotIn("Напоминание было успешно сохранено", sent.call_args.args[1])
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
        await press("back")
        await press("delete")
        await press("confirm")
        alert.assert_awaited_with("Напоминание было успешно удалено", show_alert=False)
        self.assertEqual(sent.call_args.args[1], t.EMPTY_LIST)
        self.assertIn("Добавить", sent.call_args.args[1])
        self.assertEqual(len(sent.call_args.args[2].inline_keyboard), 1)
        await press("back")
        await press("add")
        await write("cancel me")
        await press("back")
        await press("back")
        await check("home")
        self.assertFalse(s.personal(1))
        await press("holidays")
        await check("holidays", "home")
        await press("lead3")
        await press("holiday_time")
        await check("holiday_time", "holidays")
        self.assertNotIn("<blockquote>", sent.call_args.args[1])
        await write("10:30")
        self.assertIn("Отправлю в <b>10:30</b>", sent.call_args.args[1])
        await press("back")
        self.assertNotIn("<blockquote>", sent.call_args.args[1])
        self.assertEqual(s.settings(1)["status"], "off")
        await press("enable")
        await check("holidays", "home")
        self.assertIn("5206607081334906820", sent.call_args.args[1])
        self.assertIn("5366297259640135580", sent.call_args.args[1])
        self.assertIn("Напомню <b>29.12.2026 в 10:30</b>", sent.call_args.args[1])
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
            self.step(draft)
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

    async def test_holiday_effect_fallback(self):
        from aiogram.exceptions import TelegramBadRequest

        event = self.enable()
        self.now = s.local(event[2])
        self.bot.send_message.side_effect = [
            TelegramBadRequest(
                method=self.method,
                message="Telegram server says - Bad Request: PREMIUM_ACCOUNT_REQUIRED",
            ),
            None,
        ]
        await s.dispatch(self.bot)
        self.assertEqual(self.bot.send_message.await_count, 2)
        self.assertNotIn("message_effect_id", self.bot.send_message.await_args.kwargs)
        self.assertIn("Новый год", self.bot.send_message.await_args.args[1])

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
            "002:00:00",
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
        back = BACK[draft["history"][-1]] if draft["history"] else None
        self.rows = keyboards.get_reminders_keyboard(
            draft["screen"], "a" * 16, back=back, **opts
        ).inline_keyboard
        self.actions = {
            b.callback_data.split(":")[-1] for row in self.rows for b in row
        }
        self.assertEqual(
            self.rows[-1][-1 if back else 0].icon_custom_emoji_id, emoji.ICON_TOOLS
        )
        if back:
            self.assertEqual(len(self.rows[-1]), 2)
            self.assertEqual(self.rows[-1][0].text, back)
            if draft["screen"] == "preview":
                self.assertEqual(
                    self.labels()[0],
                    ["Сохранить", "Назад в карточку"]
                    if draft["version"]
                    else ["Сохранить"],
                )
            else:
                self.assertFalse(
                    any(
                        b.text.startswith("Назад ")
                        for row in self.rows[:-1]
                        for b in row
                    )
                )
            if draft["screen"] == "list":
                self.assertNotIn("add", self.actions)
        for row in self.rows:
            for btn in row:
                self.assertLessEqual(len(btn.callback_data.encode()), 64)
        return result

    async def test_draft_calendar_rich_text(self):
        from aiogram.types import MessageEntity

        d = ui.home()
        self.step(d)
        self.step(d, "add")
        self.assertEqual(self.text, t.TEXT.format(s.MAX_TEXT))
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
        self.assertIn(t.TEXT.format(s.MAX_TEXT), self.text)
        self.assertIn("<b><i>Сд</i>ел</b>", self.text)
        self.step(d, value="🔔 Сдел\n<a>", entities=entities)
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
        d = ui.home()
        self.step(d)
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
        self.assertIn(t.TEXT_EDIT.format(s.MAX_TEXT), self.text)
        self.assertNotIn("keep", self.actions)
        self.assertIn("<a href=", self.text)
        self.step(d, value="<changed>")
        d = ui.home()
        self.step(d)
        self.assertEqual(s.personal(1)[0]["body"], body)
        self.assertNotIn("resume", self.actions)
        for action in ("list", "item0", "edit_text"):
            self.step(d, action)
        self.step(d, value="<changed>")
        self.step(d, "save")
        self.assertEqual(s.personal(1)[0]["entities"], "[]")
        self.assertEqual(s.personal(1)[0]["period"], 14)
        self.step(d, "back")
        self.step(d, "add")
        self.step(d, value="discard")
        d = ui.home()
        self.step(d)
        self.step(d, "drop")
        self.assertIsNone(s.load_draft(1))

    async def test_fortnight_year(self):
        self.save(period=14)
        self.tick(1800)
        storage.close_db()
        await s.dispatch(self.bot)
        self.assertEqual(s.when(s.personal(1)[0]["due"]), "07.01.2027 в 09:00")

    async def test_holiday_in_place(self):
        alerts = self.enterContext(
            patch.object(CallbackQuery, "answer", new_callable=AsyncMock)
        )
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
        self.assertEqual((await state.get_data())["screen"], "holiday_time")
        await click("hour13")
        self.assertEqual(s.settings(1)["clock"], "13:00")
        await click("back")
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
        self.assertEqual(send.await_count, 4)
        self.assertEqual(edit.await_count, 5)
        self.assertEqual(
            [c.args[0] for c in alerts.await_args_list],
            ["Уведомления были успешно включены", "Уведомления были успешно выключены"],
        )
        self.assertTrue(all(not c.kwargs["show_alert"] for c in alerts.await_args_list))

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

    async def test_study_search_and_schedule(self):
        day = self.now.date().isoformat()
        self.snapshot({day: [[2, "Мат. анализ", "Иванов И И", "101", "ПИбд-12"]]})
        storage.favorite_groups[1] = "ПИбд-11"
        d = ui.home()
        for a in (None, "study", "s_groups"):
            self.step(d, a)
        self.assertIn("s_fav", self.actions)
        self.assertIn(["Избранная (ПИбд–11)"], self.labels())
        self.step(d, value="ПИ12")
        self.step(d, "s_item0")
        self.assertEqual(study.settings(1)["group"], "ПИбд-12")
        self.assertEqual(storage.favorite_groups[1], "ПИбд-11")
        self.assertFalse(study.settings(2)["group"])
        for a in ("s_pairs", "s_toggle", "s_lead10"):
            self.step(d, a)
        self.assertEqual(self.step(d, value="-5"), "minutes")
        self.step(d, value="17")
        self.assertEqual(study.settings(1)["lead"], 17)
        for a in ("back", "s_summary", "s_toggle", "s_clock"):
            self.step(d, a)
        self.step(d, value="09:00:15")
        self.assertEqual(study.settings(1)["clock"], "09:00:15")
        self.tick(75)
        await s.dispatch(self.bot)
        self.bot.send_message.assert_awaited_once()
        self.assertIn("Мат. анализ", self.bot.send_message.call_args.args[1])
        self.assertNotIn("Сроки сдачи", self.bot.send_message.call_args.args[1])

    async def test_parallel_slots_and_summary(self):
        day = self.now.date().isoformat()
        first = [2, "Практика", "Иванов И И", "А<1>", "1 п/г"]
        second = [2, "Лекция", "Петров П П", "Б", "2 п/г"]
        self.snapshot({day: [first, second, first, [4, "Физика", "", "В", ""]]})
        study.change(
            1,
            group="ПИбд-12",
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
        from services import timetable as tt
        import re

        self.assertIn("<b>Напоминание о паре</b>", body)
        self.assertNotIn("24.12", body)
        links = re.findall("start=tr_([a-f0-9]+)'>([^<]+)</a>", body)
        self.assertEqual(len(links), 2)
        for token, label in links:
            link = tt.resolve_teacher_link(token)
            self.assertEqual(label, tt.format_teacher_name(link["teacher"]))
            self.assertEqual((link["group"], link["day"]), ("ПИбд-12", day))
        self.tick(15)
        await s.dispatch(self.bot)
        self.assertIn(
            "Напоминание о расписании", self.bot.send_message.call_args.args[1]
        )
        self.assertNotIn("Окно", self.bot.send_message.call_args.args[1])
        summary = self.bot.send_message.call_args.args[1]
        self.assertIn("<blockquote><b>24 декабря</b>, четверг</blockquote>", summary)
        self.assertIn(body.split("\n\n", 1)[1], summary)
        self.assertIn("Физика", summary)
        storage.close_db()
        study.change(1, lead=30)
        self.tick(1800)
        await s.dispatch(self.bot)
        self.assertEqual(self.bot.send_message.await_count, 2)
        study.change(1, pairs=False)
        self.tick(3 * 3600)
        await s.dispatch(self.bot)
        self.assertEqual(self.bot.send_message.await_count, 2)

    def test_retired_events_migration(self):
        import json

        self.save()
        self.enable()
        db = storage._get_connection()
        with db:
            db.execute(
                "ALTER TABLE study_settings ADD COLUMN baseline TEXT DEFAULT '{}'"
            )
            for uid, enabled in ((1, True), (2, False)):
                old = dict(
                    enabled=enabled,
                    group="ПИбд-12",
                    pairs=True,
                    changes=True,
                    summary=True,
                    deadlines=True,
                    lead=125,
                    clock="09:00:15",
                )
                db.execute(
                    "INSERT INTO study_settings(user_id,prefs) VALUES(?,?)",
                    (uid, json.dumps(old)),
                )
            for kind in ("pairs", "summary", "changes", "deadlines"):
                db.execute(
                    "INSERT INTO study_events(user_id,id,kind,body,due,ready,expires) VALUES(1,?,?,'test',1,1,2)",
                    (kind, kind),
                )
            db.execute(
                "CREATE TABLE study_deadlines(user_id INTEGER,id TEXT,title TEXT,subject TEXT,due INTEGER,lead INTEGER)"
            )
            db.execute(
                "INSERT INTO study_deadlines VALUES(1,'id','title','',?,0)", (self.due,)
            )
        for _ in range(2):
            storage.close_db()
            db = storage._get_connection()
            self.assertEqual(
                {
                    r[0]
                    for r in db.execute(
                        "SELECT kind FROM study_events WHERE status='active'"
                    )
                },
                {"pairs", "summary"},
            )
            self.assertEqual(
                db.execute(
                    "SELECT title FROM study_deadlines WHERE user_id=1"
                ).fetchone()[0],
                "title",
            )
            self.assertNotIn("deadlines", study.settings(1))
            self.assertEqual(len(s.personal(1)), 1)
            self.assertEqual(s.settings(1)["status"], "active")
            p = study.settings(1)
            self.assertNotIn("enabled", p)
            self.assertNotIn("changes", p)
            self.assertTrue(p["pairs"] and p["summary"])
            self.assertFalse(study.settings(2)["pairs"])
            self.assertEqual(p["lead"], 125)
            self.assertEqual(p["clock"], "09:00:15")

    async def test_schedule_recalculation(self):
        day = self.now.date().isoformat()
        self.snapshot({day: [[2, "Старая", "", "", ""]]})
        study.change(1, pairs=True, lead=60, group="ПИбд-12")
        self.snapshot({day: [[3, "Новая", "", "", ""]]}, 2)
        self.tick()
        await s.dispatch(self.bot)
        self.bot.send_message.assert_not_called()
        self.tick(90 * 60)
        await s.dispatch(self.bot)
        self.assertIn("Новая", self.bot.send_message.call_args.args[1])

    async def test_empty_day_and_new_week(self):
        self.snapshot({"2026-12-24": [], "2026-12-25": []})
        study.change(1, group="ПИбд-12", summary=True, clock="09:00", pairs=True)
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
        self.assertNotIn("<blockquote>", self.text)
        self.step(d, "hour10")
        self.assertNotIn("<blockquote>", self.text)
        self.step(d, value="09:30:15")
        self.assertEqual(s.settings(1)["clock"], "09:30:15")
        self.assertIn(
            "<blockquote>Отправлю в <b>09:30:15</b></blockquote>", self.text
        )
        self.step(d, "back")
        self.step(d, "holiday_time")
        self.assertNotIn("<blockquote>", self.text)
        self.step(d, "back")
        self.step(d, "enable")
        self.assertEqual(s.when(s.settings(1)["due"]), "25.12.2026 в 09:30:15")
        self.now = s.local(s.settings(1)["due"])
        await s.dispatch(self.bot)
        self.step(d, "disable")
        self.assertEqual(s.settings(1)["status"], "off")

    async def test_study_retry_and_disable(self):
        self.snapshot({"2026-12-24": [[2, "Предмет", "Иванов", "А", ""]]})
        study.change(1, group="ПИбд-12", pairs=True, lead=60)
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
        self.assertFalse(study.settings(1)["pairs"])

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
        self.assertNotIn("Можете просто отправить", send.call_args.args[1])
        self.assertIn("5447644880824181073", send.call_args.args[1])
        await main.ExitAnonOnCommandMiddleware()(
            AsyncMock(), Mock(text="/start"), {"state": state}
        )
        self.assertIsNone(await state.get_state())
        self.assertEqual(s.load_draft(1)["body"], "<hello>")
        self.assertEqual(s.load_draft(1)["screen"], "date")

    def labels(self):
        return [[button.text for button in row] for row in self.rows]

    def test_home_without_holiday_status(self):
        d = ui.home()
        self.step(d)
        self.assertEqual(self.text, t.ICON + "<b>Напоминалки</b>\n\n" + t.EMPTY)
        self.assertEqual(
            self.rows[-1][1].icon_custom_emoji_id, emoji.ICON_REMINDERS_AUTO
        )
        self.step(d, "holidays")
        self.assertIn("5210952531676504517", self.text)
        self.assertIn(f"Уведомления <b>{t.OFF}</b>", self.text)
        self.assertNotIn(f"Уведомления <b>{t.OFF}</b>.", self.text)
        self.assertNotIn("Ульяновск", self.text)
        self.assertNotIn("<blockquote>", self.text)
        self.step(d, "enable")
        self.assertIn("5206607081334906820", self.text)
        self.assertIn(f"Уведомления <b>{t.ON}</b>", self.text)
        self.assertIn("5366297259640135580", self.text)
        self.assertIn("Напомню <b>", self.text)
        self.assertNotIn("Ульяновск", self.text)
        self.step(d, "back")
        self.assertEqual(self.text, t.HOME.format(t.EMPTY))
        self.save()
        self.step(d)
        nearest = self.text
        self.assertIn("Ближайшее напоминание", nearest)
        self.assertNotIn("🇷🇺", nearest)
        self.step(d, "holidays")
        self.step(d, "disable")
        self.assertNotIn("<blockquote>", self.text)
        self.step(d, "back")
        self.assertEqual(self.text, nearest)

    def test_nearest_formatted(self):
        import json
        from aiogram.types import MessageEntity

        entities = [
            MessageEntity(type="bold", offset=0, length=4).model_dump(
                mode="json", exclude_none=True
            ),
            MessageEntity(
                type="custom_emoji",
                offset=5,
                length=2,
                custom_emoji_id=emoji.ICON_REMINDERS,
            ).model_dump(mode="json", exclude_none=True),
        ]
        self.assertEqual(
            s.save(1, "a", "Сдел 🔔 текст", self.due, 0, entities=json.dumps(entities)),
            "saved",
        )
        d = ui.home()
        self.step(d)
        self.assertIn(
            "<blockquote><b>Сдел</b> <tg-emoji emoji-id='"
            + emoji.ICON_REMINDERS
            + "'>🔔</tg-emoji> текст</blockquote>",
            self.text,
        )

    def test_exact_layout_and_replace_draft(self):
        self.save()
        d = ui.home()
        self.step(d)
        base = [
            ["Добавить"],
            ["Мои", "Учебные", "Праздники"],
            ["Назад в инструменты", "Автоудаление"],
        ]
        self.assertEqual(self.labels(), base)
        self.step(d, "add")
        self.assertEqual(
            self.labels(), [["Назад в напоминалки", "Назад в инструменты"]]
        )
        self.step(d, value="первая")
        d = ui.home()
        self.step(d)
        self.assertEqual(
            self.labels(),
            [["Добавить", "Черновик"], ["Удалить черновик"], base[1], base[2]],
        )
        old = s.load_draft(1)["key"]
        self.step(d, "add")
        self.assertNotEqual(d["key"], old)
        self.assertNotIn("body", d)
        for a in ("today", "hour12", "period1"):
            if a == "today":
                self.step(d, value="вторая")
            self.step(d, a)
        self.assertEqual(
            self.labels(),
            [
                ["Сохранить"],
                ["Назад к повтору", "Назад в инструменты"],
            ],
        )
        self.assertNotIn("leave_preview", self.actions)
        d = ui.home()
        self.step(d)
        self.step(d, "resume")
        self.assertEqual(d["screen"], "preview")
        d = ui.home()
        self.step(d)
        self.step(d, "drop")
        self.assertEqual(self.labels(), base)
        self.assertIsNone(s.load_draft(1))
        self.assertEqual(len(s.personal(1)), 1)

    def test_date_components(self):
        for sequence in (
            ("2028", "февраль", "29"),
            ("29", "февраля", "2028"),
            ("Февраль", "2028", "29"),
            ("29", "2028", "февраль"),
            ("2028", "29", "февраля"),
        ):
            d = dict(screen="date", history=["home", "text"])
            for v in sequence:
                self.assertIsNone(ui.input_value(d, v))
            self.assertEqual(d["screen"], "time")
            self.assertEqual(d["day"].isoformat(), "2028-02-29")
        for path in ((), ("years",), ("years", "y2028"), ("years", "y2028", "m2")):
            d = ui.home()
            self.step(d)
            self.step(d, "add")
            self.step(d, value="Дело")
            for action in path:
                self.step(d, action)
            if not path:
                self.assertIn(t.CALENDAR["date"], self.text)
            self.assertNotIn("Можете просто отправить", self.text)
            self.step(d, value="2029.03.01")
            self.assertEqual(d["day"].isoformat(), "2029-03-01")
        d = ui.home()
        self.step(d)
        self.step(d, "add")
        self.step(d, value="Дело")
        self.step(d, value="декабрь")
        self.assertIn("Выбрано — <b>декабрь</b>", self.text)
        self.step(d, value="25")
        self.assertIn("Выбрано — <b>25 декабря</b>", self.text)
        from itertools import permutations

        for seq in permutations(("12", "октября", "2027")):
            for editing in (0, 1):
                d = dict(
                    screen="date",
                    history=["home", "card" if editing else "text"],
                    version=editing,
                )
                for value in seq:
                    self.assertIsNone(ui.input_value(d, value))
                    self.assertNotEqual(d["screen"], "ambiguous")
                self.assertEqual(d["day"].isoformat(), "2027-10-12")

    def test_partial_date_recovery(self):
        d = dict(screen="date", history=["home", "text"])
        self.assertEqual(ui.input_value(d, "2025"), "date")
        ui.input_value(d, "2026")
        self.assertEqual(ui.input_value(d, "ноября"), "date")
        self.assertEqual(d["parts"], {"year": 2026})
        ui.input_value(d, "декабрь")
        self.assertEqual(ui.input_value(d, "23"), "date")
        self.assertEqual(d["parts"], {"year": 2026, "month": 12})
        ui.input_value(d, "25")
        self.assertEqual(d["day"].isoformat(), "2026-12-25")
        d = dict(screen="date", history=["home", "text"])
        ui.input_value(d, "29")
        ui.input_value(d, "февраля")
        self.assertEqual(ui.input_value(d, "2027"), "date")
        self.assertEqual(d["parts"], {"day": 29, "month": 2})
        ui.input_value(d, "2028")
        self.assertEqual(d["day"].isoformat(), "2028-02-29")

    def test_independent_study_layout(self):
        from data.study_reminders.texts import duration

        self.snapshot({})
        d = ui.home()
        self.step(d)
        self.step(d, "study")
        self.assertFalse(
            {"s_pairs", "s_deadlines", "s_summary", "s_toggle"} & self.actions
        )
        for action in ("s_pairs", "s_summary", "s_toggle"):
            self.assertEqual(ui.act(1, d, action), "group")
            self.assertEqual(d["screen"], "study")
        study.change(1, group="ПИбд-12")
        self.step(d)
        self.assertEqual(
            self.labels()[:2], [["Выбрать группу"], ["О парах", "Личное расписание"]]
        )
        self.assertIn(
            "<tg-emoji emoji-id='5456140674028019486'>⚡️</tg-emoji> "
            "Ваша группа — <b>ПИбд–12</b>\n",
            self.text,
        )
        self.assertIn(
            "<tg-emoji emoji-id='5210952531676504517'>❌</tg-emoji> "
            "Уведомления о парах <b>выключены</b>",
            self.text,
        )
        self.assertIn(
            "<tg-emoji emoji-id='5210952531676504517'>❌</tg-emoji> "
            "Уведомления о расписании <b>выключены</b>",
            self.text,
        )
        self.assertNotIn("s_toggle", self.actions)
        self.step(d, "s_pairs")
        self.assertEqual(
            self.labels()[1:6],
            [
                ["5 минут", "10 минут"],
                ["15 минут", "30 минут"],
                ["1 час", "2 часа"],
                ["3 часа", "4 часа"],
                ["5 часов", "6 часов"],
            ],
        )
        for n, expected in (
            (1, "1 минута"),
            (11, "11 минут"),
            (21, "21 минута"),
            (22, "22 минуты"),
            (90, "1 час 30 минут"),
            (125, "2 часа 5 минут"),
            (1440, "24 часа"),
        ):
            self.assertEqual(len(self.rows), 7)
            self.assertEqual(duration(n), expected)
            self.step(d, value=str(n))
            self.assertIn(expected.replace("минута", "минуту"), self.text)
            self.assertEqual(
                [
                    b.text
                    for row in self.rows
                    for b in row
                    if b.icon_custom_emoji_id == emoji.ICON_CURRENT_FLOOR
                ],
                ["Включить"] + ([expected] if n in INTERVALS else []),
            )
        self.step(d, "s_toggle")
        self.step(d, "back")
        self.assertIn(
            "<tg-emoji emoji-id='5206607081334906820'>✅</tg-emoji> "
            "Уведомления о парах <b>включены</b>",
            self.text,
        )
        self.assertEqual(
            self.rows[1][0].icon_custom_emoji_id, emoji.ICON_REMINDERS_PAIRS
        )
        self.assertEqual(
            self.rows[1][1].icon_custom_emoji_id, emoji.ICON_REMINDERS_SCHEDULE
        )
        for a in ("s_summary", "s_toggle", "back", "s_pairs", "s_toggle", "back"):
            self.step(d, a)
        storage.close_db()
        self.assertFalse(study.settings(1)["pairs"])
        self.assertTrue(study.settings(1)["summary"])
        self.assertNotIn("deadlines", study.settings(1))

    async def test_screen_transport(self):
        alert = self.enterContext(
            patch.object(CallbackQuery, "answer", new_callable=AsyncMock)
        )
        self.snapshot({})
        study.change(1, group="ПИбд-12")
        state = FSMContext(
            storage=MemoryStorage(), key=StorageKey(bot_id=10, chat_id=1, user_id=1)
        )
        send = self.enterContext(
            patch.object(ui, "send_text_menu", new_callable=AsyncMock)
        )
        edit = self.enterContext(
            patch.object(ui, "edit_text_menu", new_callable=AsyncMock)
        )
        self.enterContext(patch.object(ui, "safe_answer", new_callable=AsyncMock))
        self.enterContext(patch.object(ui, "safe_delete", new_callable=AsyncMock))

        async def click(action):
            data = await state.get_data()
            key = next(k for k in data["allowed"] if k.endswith(":" + action))
            await ui.process(self.callback(key), state)
            return key

        async def write(value):
            await ui.receive(
                self.callback("x").message.model_copy(update={"text": value}), state
            )

        await ui.start(self.callback("tool_reminders"), state)
        await click("add")
        await write("test")
        storage.last_messages[1] = 7
        send.reset_mock()
        for a in ("years", "years_next", "years_prev", "y2028", "m2"):
            await click(a)
        await write("30.02.2028")
        self.assertNotIn("Можете просто отправить", send.call_args.args[1])
        self.assertEqual(
            send.call_args.args[2].inline_keyboard[0][0].text, "Назад к дате"
        )
        await click("retry")
        self.assertEqual((await state.get_data())["parts"], {"year": 2028, "month": 2})
        await click("d29")
        self.assertEqual(edit.await_count, 5)
        self.assertEqual(send.await_count, 3)
        await ui.start(self.callback("tool_reminders"), state)
        send.reset_mock()
        edit.reset_mock()
        old = await click("drop")
        await ui.process(self.callback(old), state)
        alert.assert_awaited_once_with("Черновик был успешно удалён", show_alert=False)
        edit.assert_awaited_once()
        send.assert_not_awaited()
        await click("study")
        for action in ("s_pairs", "s_summary", "s_groups"):
            send.reset_mock()
            edit.reset_mock()
            await click(action)
            send.assert_awaited_once()
            edit.assert_not_awaited()
            await click("back")
            self.assertEqual(send.await_count, 2)
            edit.assert_not_awaited()

    def notification_buttons(self, call):
        rows = call.kwargs["reply_markup"].inline_keyboard
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(rows[0]), 2)
        read, right = rows[0]
        self.assertEqual(read, keyboards.get_read_button().inline_keyboard[0][0])
        self.assertLessEqual(len(right.callback_data.encode()), 64)
        return right

    async def test_notification_controls(self):
        alerts = self.enterContext(
            patch.object(CallbackQuery, "answer", new_callable=AsyncMock)
        )
        self.save("one")
        self.save("repeat", 14)
        self.save("other", 7)
        self.tick()
        await s.dispatch(self.bot)
        buttons = [
            self.notification_buttons(c) for c in self.bot.send_message.await_args_list
        ]
        self.assertCountEqual(
            [b.text for b in buttons], ["В напоминалки", "Отключить", "Отключить"]
        )
        controls = (
            storage._get_connection()
            .execute("SELECT token FROM reminder_controls WHERE ref='repeat'")
            .fetchone()[0]
        )
        self.assertIn("rem:stop:" + controls, [b.callback_data for b in buttons])
        state = FSMContext(
            storage=MemoryStorage(), key=StorageKey(bot_id=10, chat_id=1, user_id=1)
        )
        self.enterContext(patch.object(ui, "safe_answer", new_callable=AsyncMock))
        edit = self.enterContext(
            patch.object(Message, "edit_reply_markup", new_callable=AsyncMock)
        )
        storage.close_db()
        self.assertFalse(s.notification_action(2, controls))
        self.assertEqual(len(s.personal(1)), 2)
        key = "rem:stop:" + controls
        await ui.process(self.callback(key), state)
        await ui.process(self.callback(key), state)
        edit.assert_awaited_once()
        self.assertEqual(
            edit.call_args.kwargs["reply_markup"].inline_keyboard[0][1].text,
            "В напоминалки",
        )
        alerts.assert_awaited_once_with("Уведомление было успешно отключено", show_alert=False)
        self.assertEqual([r["id"] for r in s.personal(1)], ["other"])

    async def test_topic_controls(self):
        self.snapshot({"2026-12-24": [[2, "Мат", "", "", ""]]})
        study.change(
            1, group="ПИбд-12", pairs=True, lead=60, summary=True, clock="09:00"
        )
        self.tick()
        await s.dispatch(self.bot)
        self.assertEqual(self.bot.send_message.await_count, 2)
        by_kind = {}
        for call in self.bot.send_message.await_args_list:
            right = self.notification_buttons(call)
            self.assertEqual(right.text, "Отключить")
            token = right.callback_data.split(":")[-1]
            kind = (
                storage._get_connection()
                .execute("SELECT kind FROM reminder_controls WHERE token=?", (token,))
                .fetchone()[0]
            )
            by_kind[kind] = token
        self.assertEqual(set(by_kind), {"pairs", "summary"})
        self.assertTrue(s.notification_action(1, by_kind["pairs"]))
        self.assertFalse(study.settings(1)["pairs"])
        self.assertTrue(study.settings(1)["summary"])
        study.change(1, summary=False)
        study.change(1, summary=True)
        self.assertFalse(s.notification_action(1, by_kind["summary"]))
        self.now = s.local(self.enable(0)[2])
        await s.dispatch(self.bot)
        right = self.notification_buttons(self.bot.send_message.call_args)
        self.assertTrue(s.notification_action(1, right.callback_data.split(":")[-1]))
        self.assertEqual(s.settings(1)["status"], "off")
        self.assertTrue(study.settings(1)["summary"])

    async def test_failed_save_and_alert(self):
        state = FSMContext(
            storage=MemoryStorage(), key=StorageKey(bot_id=10, chat_id=1, user_id=1)
        )
        send = self.enterContext(
            patch.object(ui, "send_text_menu", new_callable=AsyncMock)
        )
        self.enterContext(patch.object(ui, "edit_text_menu", send))
        answer = self.enterContext(
            patch.object(CallbackQuery, "answer", new_callable=AsyncMock)
        )
        d = ui.home()
        for a in (None, "add"):
            self.step(d, a)
        self.step(d, value="текст")
        for a in ("today", "hour12", "period1"):
            self.step(d, a)
        await ui.show(self.callback("x").message, state, d)

        async def click(action):
            data = await state.get_data()
            await ui.process(
                self.callback(
                    next(k for k in data["allowed"] if k.endswith(":" + action))
                ),
                state,
            )

        with patch.object(s, "save", side_effect=sqlite3.OperationalError("locked")):
            await click("save")
        self.assertIn("5447644880824181073", send.call_args.args[1])
        self.assertFalse(s.personal(1))
        self.assertEqual(s.load_draft(1)["screen"], "preview")
        self.assertFalse(answer.call_args.kwargs.get("show_alert"))
        await click("retry")
        answer.reset_mock()
        await click("save")
        answer.assert_awaited_once_with("Напоминание было успешно сохранено", show_alert=False)
        self.assertEqual(len(s.personal(1)), 1)
        self.assertEqual((await state.get_data())["screen"], "list")

    async def test_real_menu_helpers(self):
        alerts = self.enterContext(
            patch.object(CallbackQuery, "answer", new_callable=AsyncMock)
        )
        state = FSMContext(
            storage=MemoryStorage(), key=StorageKey(bot_id=10, chat_id=1, user_id=1)
        )
        events = []
        sequence = 10
        bot = Mock()

        async def remove(chat_id, message_id):
            events.append(("delete", message_id))

        bot.delete_message = AsyncMock(side_effect=remove)

        async def answer(message, **kwargs):
            nonlocal sequence
            sequence += 1
            events.append(("send", sequence, kwargs))
            return Mock(message_id=sequence)

        async def edit(message, **kwargs):
            events.append(("edit", message.message_id, kwargs))

        self.enterContext(patch.object(Message, "answer", answer))
        self.enterContext(patch.object(Message, "edit_text", edit))
        self.enterContext(patch.object(Message, "delete", new_callable=AsyncMock))
        self.enterContext(patch.object(ui, "safe_answer", new_callable=AsyncMock))

        def msg():
            return (
                self.callback("x")
                .message.model_copy(update={"message_id": sequence})
                .as_(bot)
            )

        async def move(action, mode="send", value=None):
            events.clear()
            old = sequence
            if value is not None:
                await ui.receive(
                    msg().model_copy(update={"text": value, "message_id": 1000}), state
                )
            else:
                data = await state.get_data()
                key = next(k for k in data["allowed"] if k.endswith(":" + action))
                await ui.process(
                    self.callback(key).model_copy(update={"message": msg()}), state
                )
            expected = ["edit"] if mode == "edit" else ["delete", "send"]
            self.assertEqual([e[0] for e in events], expected, (action, value))
            self.assertEqual(events[0][1], old)
            rows = events[-1][2]["reply_markup"].inline_keyboard
            screen = (await state.get_data())["screen"]
            if screen != "home":
                self.assertEqual(len(rows[-1]), 2)
                self.assertEqual(rows[-1][-1].text, "Назад в инструменты")
                if screen != "preview":
                    self.assertFalse(
                        any(
                            b.text.startswith("Назад ")
                            for row in rows[:-1]
                            for b in row
                        )
                    )
            return rows

        async def invalid(value, label):
            rows = await move(None, value=value)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0][0].text, label)
            text = events[-1][2]["text"]
            self.assertTrue(
                text.startswith(
                    "<tg-emoji emoji-id='5447644880824181073'>⚠️</tg-emoji> "
                )
            )
            self.assertNotIn("<b>Ошибка</b>", text)
            self.assertNotIn(t.ICON, text)
            await move("retry")

        self.snapshot({})
        study.change(1, group="ПИбд-12")
        for i in range(7):
            self.save(str(i))
        await ui.show(msg(), state, ui.home())
        await move("study")
        for action in ("s_pairs", "s_summary"):
            rows = await move(action)
            self.assertEqual(rows[-1][0].text, "Назад к учебным")
            self.assertEqual(rows[0][0].text, "Включить")
            text = events[-1][2]["text"]
            self.assertIn("Уведомления <b>выключены</b>", text)
            if action == "s_pairs":
                self.assertIn(
                    "Выберите <b>другой вариант</b> из предложенных кнопок ниже",
                    text,
                )
            rows = await move("s_toggle", "edit")
            if action == "s_pairs":
                await move("s_lead30", "edit")
            else:
                self.assertEqual(
                    [[b.text for b in row] for row in rows],
                    [
                        ["Выключить"],
                        ["Изменить время", "В дни без пар"],
                        ["Назад к учебным", "Назад в инструменты"],
                    ],
                )
                self.assertIsNone(rows[1][1].icon_custom_emoji_id)
                self.assertIn(
                    "✅</tg-emoji> Уведомления <b>включены</b>",
                    events[-1][2]["text"],
                )
                self.assertIn(
                    "<b>В 07:30</b> пришлю расписание пар... "
                    "В дни без пар расписание <b>не придёт</b>.",
                    events[-1][2]["text"],
                )
                self.assertIn(
                    "Вы можете менять <b>соответствующие настройки</b>, "
                    "используя кнопки, которые можно увидеть ниже...",
                    events[-1][2]["text"],
                )
                rows = await move("s_empty", "edit")
                self.assertEqual(
                    rows[1][1].icon_custom_emoji_id, emoji.ICON_CURRENT_FLOOR
                )
                self.assertTrue(study.settings(1)["empty"])
                self.assertTrue(study.settings(1)["summary"])
                await move("s_clock")
                self.assertNotIn("<blockquote>", events[-1][2]["text"])
                await move("hour10", "edit")
                self.assertNotIn("<blockquote>", events[-1][2]["text"])
                rows = await move(None, "edit", "10:15:23")
                self.assertIn(
                    "<blockquote>Отправлю в <b>10:15:23</b></blockquote>",
                    events[-1][2]["text"],
                )
                self.assertEqual(study.settings(1)["clock"], "10:15:23")
                self.assertEqual(
                    [
                        b.text
                        for row in rows
                        for b in row
                        if b.icon_custom_emoji_id == emoji.ICON_CURRENT_FLOOR
                    ],
                    [],
                )
                await move("back")
            await move("back")
        await move("s_groups")
        study.timetable.snapshot["groups"].update({f"ПИбд-{i}": {} for i in range(20)})
        await move(None, value="ПИ")
        await move("s_next", "edit")
        await move("s_prev", "edit")
        await move("back")
        await move("back")
        await move("back")
        await move("holidays")
        await move("lead3", "edit")
        await move("holiday_time")
        await move("hour11", "edit")
        await move(None, "edit", "11:12:13")
        self.assertEqual(s.settings(1)["clock"], "11:12:13")
        await move("back")
        await move("back")
        await move("auto")
        await move("auto15", "edit")
        await move(None, "edit", "111")
        await invalid("1441", "Назад к автоудалению")
        self.assertEqual(s.auto_settings(1)["minutes"], 111)
        await move("back")
        await move("list")
        await move("next", "edit")
        await move("prev", "edit")
        await move("item0")
        await move("delete")
        await move("back")
        original = dict(s.personal(1, "0"))
        for field in ("text", "date", "repeat"):
            await move("edit_" + field)
            if field == "text":
                self.assertIn(t.TEXT_EDIT.format(s.MAX_TEXT), events[-1][2]["text"])
                await invalid(" ", "Назад к тексту")
                await move(None, value="временная правка")
            elif field == "date":
                self.assertIn("<b>Дата и время</b>", events[-1][2]["text"])
                self.assertIn(
                    "вместо тех, на которые нужно заменить <b>предыдущий вариант</b>",
                    events[-1][2]["text"],
                )
                self.assertIn(
                    f"<blockquote>{s.when(original['due'])}</blockquote>",
                    events[-1][2]["text"],
                )
                await move(None, value="2028.01.01")
                await move("hour15")
            else:
                await move("period14")
            rows = await move("back")
            if field == "text":
                await move("back")
            elif field == "date":
                self.assertFalse(
                    any(btn.icon_custom_emoji_id for row in rows[:-1] for btn in row)
                )
                await move("back")
                await move("tomorrow")
                await move(None, value="12:30:45")
            else:
                await move("period1")
            if field != "text":
                await move("leave_preview")
            self.assertEqual((await state.get_data())["screen"], "card")
            self.assertIsNone(s.load_draft(1))
            self.assertEqual(dict(s.personal(1, "0")), original)
        await move("back")
        await move("back")
        await move("add")
        await invalid(" ", "Назад к тексту")
        await move(None, value="Данные")
        await invalid("32.12.2026", "Назад к дате")
        self.assertEqual(s.load_draft(1)["body"], "Данные")
        for action in ("years", "years_next", "years_prev", "y2028", "m2"):
            await move(action, "edit")
        await move("d29")
        await invalid("25:10", "Назад ко времени")
        self.assertEqual(s.load_draft(1)["day"].isoformat(), "2028-02-29")
        await move(None, value="12:00")
        await move("period14")
        for label in (
            "Назад к повтору",
            "Назад ко времени",
            "Назад к числу",
            "Назад к месяцу",
            "Назад к году",
            "Назад к дате",
            "Назад к тексту",
        ):
            self.assertEqual(
                events[-1][2]["reply_markup"].inline_keyboard[-1][0].text, label
            )
            await move(
                "back",
                "edit"
                if label in ("Назад к месяцу", "Назад к году", "Назад к дате")
                else "send",
            )
        self.assertEqual(alerts.await_count, 2)
        self.assertIn("Данные", events[-1][2]["text"])
        await move("back")
        await move("resume")
        self.assertEqual((await state.get_data())["body"], "Данные")

    async def test_retired_events_do_not_affect_active_notifications(self):
        import json

        self.snapshot({"2026-12-24": [[2, "Математика", "Иванов", "А", ""]]})
        self.save()
        self.enable()
        storage.favorite_groups[1] = "ПИбд-11"
        study.change(
            1, group="ПИбд-12", pairs=True, lead=60, summary=True, clock="09:00"
        )
        db = storage._get_connection()
        with db:
            db.execute(
                "UPDATE study_settings SET prefs=json_set(prefs,'$.deadlines',1) WHERE user_id=1"
            )
            db.execute(
                "UPDATE study_events SET body=body||' УСТАРЕВШИЙ ТЕКСТ' WHERE kind='summary'"
            )
            for status in ("active", "sending"):
                db.execute(
                    "INSERT INTO study_events(user_id,id,kind,body,due,ready,expires,status) VALUES(1,?,'deadlines','УСТАРЕВШИЙ ТЕКСТ',?,?,?,?)",
                    (status, self.due, self.due, self.due + 600, status),
                )
            db.execute(
                "INSERT INTO reminder_drafts VALUES(?,?,?)",
                (
                    2,
                    "old",
                    json.dumps(dict(key="old", deadline=True, screen="deadline_title")),
                ),
            )
        storage.close_db()
        self.assertIsNone(s.load_draft(2))
        self.assertEqual(storage.favorite_groups[1], "ПИбд-11")
        self.assertEqual(study.settings(1)["group"], "ПИбд-12")
        self.assertNotIn("deadlines", study.settings(1))
        self.assertEqual(s.settings(1)["status"], "active")
        self.tick()
        await s.dispatch(self.bot)
        self.assertEqual(self.bot.send_message.await_count, 3)
        sent = " ".join(c.args[1] for c in self.bot.send_message.await_args_list)
        self.assertNotIn("УСТАРЕВШИЙ ТЕКСТ", sent)
        self.assertIn("Напоминание о расписании", sent)
        self.assertIn("Напоминание о паре", sent)
        self.assertIn("&lt;b&gt;&amp;", sent)
        self.assertFalse(s.personal(1))
        state = FSMContext(
            storage=MemoryStorage(), key=StorageKey(bot_id=10, chat_id=1, user_id=1)
        )
        with patch.object(ui, "safe_answer", new_callable=AsyncMock) as answer:
            for data in ("rem:tasks:open", "rem:x:s_deadlines", "rem:x:s_new"):
                await ui.process(self.callback(data), state)
                self.assertEqual(answer.call_args.args[1], t.STALE)
        self.assertIsNone(await state.get_state())

    def test_edit_is_transient(self):
        from aiogram.types import MessageEntity

        self.save("a")
        self.save("b")
        original = dict(s.personal(1, "b"))
        for field, previous in (
            ("text", "text"),
            ("date", "time"),
            ("repeat", "repeat"),
        ):
            d = ui.home()
            self.step(d)
            self.step(d, "add")
            self.assertIsNone(s.load_draft(1))
            self.step(d, value="черновик")
            d = ui.home()
            for action in (None, "list", "item1"):
                self.step(d, action)
            self.assertEqual(s.load_draft(1)["body"], "черновик")
            self.step(d, "edit_" + field)
            self.assertIsNone(s.load_draft(1))
            if field == "text":
                self.step(
                    d,
                    value="😀&",
                    entities=[MessageEntity(type="bold", offset=0, length=3)],
                )
                self.assertIn("<b>😀&amp;</b>", self.text)
            elif field == "date":
                self.step(d, "tomorrow")
                self.step(d, value="09:30:15")
            else:
                self.step(d, "period14")
            self.assertEqual(
                self.labels(),
                [
                    ["Сохранить", "Назад в карточку"],
                    [BACK[previous], "Назад в инструменты"],
                ],
            )
            self.assertIsNone(s.load_draft(1))
            self.step(d, "back")
            self.assertEqual(d["screen"], previous)
            if field == "date":
                self.assertNotIn("current", self.actions)
                self.assertIn("09:30:15", self.text)
                self.assertFalse(
                    any(b.icon_custom_emoji_id for row in self.rows[:-1] for b in row)
                )
                self.step(d, "back")
            self.step(d, "back")
            self.assertEqual(d["screen"], "card")
            self.assertEqual(dict(s.personal(1, "b")), original)
            self.assertIsNone(s.load_draft(1))
        self.step(d, "edit_text")
        self.step(
            d,
            value="Правка",
            entities=[MessageEntity(type="italic", offset=0, length=6)],
        )
        self.assertEqual(self.step(d, "save"), "saved")
        self.assertEqual(s.personal(1, "a")["version"], 1)
        self.assertIn("italic", s.personal(1, "b")["entities"])
        self.assertEqual(s.personal(1, "b")["version"], 2)

    async def test_developer_previews(self):
        from aiogram.filters import CommandObject
        from aiogram import Bot

        rows = [[2, "<Курс>", "Тест И И", "123", "ПИбд-12"], [3, "Алгебра", "", "", ""]]
        self.snapshot({"2026-12-24": rows})
        storage.favorite_groups[1] = "ПИбд-11"
        study.change(1, group="ПИбд-11", pairs=True, summary=True)
        self.save()
        self.enable()
        db = storage._get_connection()
        before = list(db.iterdump())
        reply = self.enterContext(
            patch.object(Message, "answer", new_callable=AsyncMock)
        )
        handler = next(
            h
            for h in ui.router.message.handlers
            if h.callback is ui.preview_notification
        )
        user = self.callback("x").from_user.model_copy(
            update={"username": reputation.ADMIN_USERNAME}
        )
        self.enterContext(patch.object(storage, "timetable_links", {}))
        for arg in ("pairs", "schedule", "holiday"):
            msg = self.callback("x").message.model_copy(
                update={"text": "/test_reminders " + arg}
            )
            bot = Mock(spec=Bot)
            ok, kwargs = await handler.check(msg, bot=bot)
            self.assertTrue(ok)
            command = kwargs["command"]
            self.assertEqual(command.args, arg)
            await handler.callback(msg, command)
            reply.assert_not_awaited()
            admin = msg.model_copy(update={"from_user": user})
            group = admin.model_copy(update={"chat": Chat(id=-1, type="group")})
            self.assertFalse((await handler.check(group, bot=bot))[0])
            await handler.callback(
                admin, CommandObject(command="test_reminders", args="invalid")
            )
            reply.assert_not_awaited()
            await handler.callback(admin, command)
            reply.assert_awaited_once()
            text = reply.call_args.args[0]
            if arg != "holiday":
                self.assertIn("ПИбд–12", text)
                self.assertIn("&lt;Курс&gt;", text)
                self.assertIn("start=tr_", text)
            if arg == "pairs":
                self.assertIn("09:04", text)
                self.assertNotIn("Алгебра", text)
            elif arg == "holiday":
                self.assertIn("Новый год", text)
                self.assertIn("5368446233641787523", text)
                self.assertIn(
                    reply.call_args.kwargs.get("message_effect_id"),
                    t.HOLIDAY_EFFECTS.values(),
                )
            else:
                self.assertIn("Напоминание о расписании", text)
                self.assertIn("Алгебра", text)
            buttons = reply.call_args.kwargs["reply_markup"].inline_keyboard[0]
            self.assertEqual([b.text for b in buttons], ["Прочитано", "Отключить"])
            self.assertEqual(buttons[0].callback_data, "anon_read")
            self.assertEqual(buttons[1].callback_data, "rem:demo")
            with patch.object(ui, "safe_answer", new_callable=AsyncMock) as answer:
                cb = self.callback("rem:demo").model_copy(update={"from_user": user})
                await ui.process(cb, None)
                self.assertIn("тестовое", answer.call_args.args[1])
            reply.reset_mock()
        study.timetable.snapshot["groups"] = {}
        for kind in ("pairs", "summary"):
            self.assertIn("Тестовый пример", study.preview_alert(kind))
        self.assertEqual(before, list(db.iterdump()))
        self.assertEqual(storage.favorite_groups[1], "ПИбд-11")

    async def test_study_alerts_after_commit(self):
        self.snapshot({})
        state = FSMContext(
            storage=MemoryStorage(), key=StorageKey(bot_id=10, chat_id=1, user_id=1)
        )
        send = self.enterContext(
            patch.object(ui, "send_text_menu", new_callable=AsyncMock)
        )
        self.enterContext(patch.object(ui, "edit_text_menu", send))
        self.enterContext(patch.object(ui, "safe_answer", new_callable=AsyncMock))
        self.enterContext(patch.object(ui, "safe_delete", new_callable=AsyncMock))
        alert = self.enterContext(
            patch.object(CallbackQuery, "answer", new_callable=AsyncMock)
        )

        async def click(action):
            data = await state.get_data()
            key = next(k for k in data["allowed"] if k.endswith(":" + action))
            await ui.process(self.callback(key), state)

        await ui.start(self.callback("tool_reminders"), state)
        await click("study")
        self.assertEqual(len(send.call_args.args[2].inline_keyboard), 2)
        await click("s_groups")
        await ui.receive(
            self.callback("x").message.model_copy(update={"text": "ПИ12"}), state
        )
        alert.assert_not_awaited()
        await click("s_item0")
        alert.assert_awaited_once_with("Группа была успешно выбрана", show_alert=False)
        alert.reset_mock()
        await click("s_pairs")
        with patch.object(
            study, "change", side_effect=sqlite3.OperationalError("locked")
        ):
            await click("s_toggle")
        self.assertIn("5447644880824181073", send.call_args.args[1])
        self.assertFalse(study.settings(1)["pairs"])
        await click("retry")
        await click("s_lead15")
        alert.assert_not_awaited()
        await click("s_toggle")
        self.assertTrue(study.settings(1)["pairs"])
        alert.assert_awaited_once_with("Уведомления были успешно включены", show_alert=False)
        await click("s_toggle")
        alert.assert_awaited_with("Уведомления были успешно выключены", show_alert=False)
        self.assertFalse(study.settings(1)["pairs"])
        self.assertNotIn("Уведомления были успешно выключены", send.call_args.args[1])

    def test_auto_menu_and_limits(self):
        d = ui.home()
        self.step(d)
        self.step(d, "list")
        self.assertIn("5447644880824181073", self.text)
        self.assertIn("активных напоминаний", self.text)
        self.assertEqual(
            self.labels(), [["Назад в напоминалки", "Назад в инструменты"]]
        )
        self.step(d, "back")
        self.step(d, "auto")
        self.assertEqual(self.labels()[0], ["Включить"])
        self.assertFalse(s.auto_settings(1)["enabled"])
        for bad in ("0", "-1", "1441", "1.5", "9" * 5000):
            self.assertEqual(self.step(d, value=bad), "minutes")
            self.assertEqual(s.auto_settings(1)["minutes"], 60)
        for minutes in (1, 1440, 97):
            self.step(d, value=str(minutes))
            self.assertEqual(d["screen"], "auto")
            self.assertEqual(s.auto_settings(1)["minutes"], minutes)
            self.assertIn(study.t.duration(minutes), self.text)
            self.assertEqual(len(self.rows), 6)
            self.assertEqual(
                [
                    b.text
                    for row in self.rows
                    for b in row
                    if b.icon_custom_emoji_id == emoji.ICON_CURRENT_FLOOR
                ],
                ["Включить"]
                + ([study.t.duration(minutes)] if minutes in AUTO_INTERVALS else []),
            )
        self.assertEqual(self.step(d, "enable"), "auto_enabled")
        self.step(d, "auto30")
        self.assertEqual(s.auto_settings(1)["minutes"], 30)
        self.assertEqual(self.labels()[0], ["Выключить"])
        self.step(d, "back")
        self.step(d, "holidays")
        self.assertEqual(self.labels()[0], ["Включить"])

    def pending(self):
        return (
            storage._get_connection()
            .execute("SELECT * FROM reminder_deletions ORDER BY user_id,message_id")
            .fetchall()
        )

    async def test_auto_delivery_restart_and_cancel(self):
        self.bot.delete_message = AsyncMock()
        self.save(period=7)
        s.configure_auto(1, enabled=True, minutes=1)
        self.tick()
        self.bot.send_message.return_value = self.callback("x").message
        await s.dispatch(self.bot)
        self.assertEqual(self.pending()[0]["ready"], self.due + 60)
        body = self.bot.send_message.await_args.args[1]
        self.assertIn(
            "<blockquote>Запланировано на <b>24 декабря в 09:00</b></blockquote>",
            body,
        )
        self.assertNotIn("Ульяновск", body)
        s.configure_auto(1, minutes=1440)
        storage.close_db()
        self.assertEqual(s.auto_settings(1)["minutes"], 1440)
        self.tick(59)
        await s.dispatch(self.bot)
        self.bot.delete_message.assert_not_awaited()
        self.tick(1)
        await asyncio.gather(s.dispatch(self.bot), s.dispatch(self.bot))
        self.bot.delete_message.assert_awaited_once_with(
            chat_id=1, message_id=7, request_timeout=30
        )
        self.assertEqual(s.personal(1, "a")["period"], 7)
        self.assertEqual(self.pending(), [])
        pref = s.auto_settings(1)
        msg = self.callback("x").message
        s.queue_deletion(1, pref, msg)
        s.queue_deletion(1, pref, msg)
        s.configure_auto(2, enabled=True, minutes=1)
        s.queue_deletion(2, s.auto_settings(2), msg)
        self.assertEqual(len(self.pending()), 1)
        self.assertEqual(self.pending()[0]["ready"], int(self.now.timestamp()) + 86400)
        s.queue_deletion(
            2,
            s.auto_settings(2),
            msg.model_copy(update={"chat": Chat(id=2, type="private")}),
        )
        s.configure_auto(1, enabled=False)
        s.configure_auto(1, enabled=True)
        s.queue_deletion(1, pref, msg)
        self.assertEqual([r["user_id"] for r in self.pending()], [2])
        self.tick()
        await s.delete_due(self.bot)
        self.bot.delete_message.assert_awaited_with(
            chat_id=2, message_id=7, request_timeout=30
        )
        self.assertEqual(self.pending(), [])

    async def test_auto_read_race_and_expiry(self):
        from aiogram.exceptions import TelegramBadRequest
        from handlers import anon

        cb = self.callback("anon_read")
        s.configure_auto(1, True, 1)
        s.queue_deletion(1, s.auto_settings(1), cb.message)
        self.tick()
        started = asyncio.Event()
        done = asyncio.Event()

        async def delete(**kwargs):
            started.set()
            await done.wait()
            raise TelegramBadRequest(
                method=self.method, message="message to delete not found"
            )

        self.bot.delete_message = AsyncMock(side_effect=delete)
        task = asyncio.create_task(s.delete_due(self.bot))
        await asyncio.wait_for(started.wait(), 2)
        with (
            patch.object(anon, "safe_delete", new_callable=AsyncMock) as read,
            patch.object(CallbackQuery, "answer", new_callable=AsyncMock),
        ):
            await anon.process_anon_read(cb)
            read.assert_awaited_once_with(cb.message)
        done.set()
        await task
        self.assertFalse(self.pending())
        s.queue_deletion(1, s.auto_settings(1), self.callback("x").message)
        self.tick(2 * s.DAY)
        await s.delete_due(self.bot)
        self.bot.delete_message.assert_awaited_once()
        self.assertFalse(self.pending())

    async def test_auto_holidays_study_and_retry(self):
        self.snapshot({"2026-12-24": [[2, "Мат", "", "", ""]]})
        study.change(
            1, group="ПИбд-12", pairs=True, lead=60, summary=True, clock="09:00"
        )
        s.configure_auto(1, True, 1)
        self.tick()
        self.bot.send_message.side_effect = [
            self.callback("x").message.model_copy(update={"message_id": i})
            for i in [31, 32]
        ]
        await s.dispatch(self.bot)
        self.assertEqual([r["message_id"] for r in self.pending()], [31, 32])
        self.tick()
        self.bot.delete_message = AsyncMock(
            side_effect=[
                TelegramRetryAfter(method=self.method, message="wait", retry_after=5),
                True,
                True,
            ]
        )
        self.assertEqual(await s.delete_due(self.bot), 6)
        self.tick(6)
        await s.delete_due(self.bot)
        self.assertFalse(self.pending())
        self.now = s.local(self.enable(0)[2])
        self.bot.send_message.side_effect = None
        self.bot.send_message.return_value = self.callback("x").message
        await s.dispatch(self.bot)
        self.assertEqual(self.pending()[0]["message_id"], 7)
        s.configure_auto(1, False)
        self.assertFalse(self.pending())
        self.assertTrue(study.settings(1)["pairs"])
        self.assertNotEqual(s.settings(1)["status"], "off")

    async def test_bell_calendar(self):
        from services import timetable as tt
        from data.bells import texts as bells

        days = {}
        self.snapshot(days)
        self.enterContext(patch.object(tt, "now", side_effect=lambda: self.now))
        for day in (24, 26):
            self.now = self.now.replace(day=day, hour=10, minute=15)
            storage.favorite_groups.pop(1, None)
            self.assertIn("Идёт 2 пара", await tt.bell_status_text(1))
            storage.favorite_groups[1] = "ПИбд-12"
            key = self.now.date().isoformat()
            self.assertIn("не опубликовано", await tt.bell_status_text(1))
            days[key] = []
            self.assertIn(bells.JOKE_WEEKEND, await tt.bell_status_text(1))
            study.timetable.failed = True
            self.assertIn("не опубликовано", await tt.bell_status_text(1))
            study.timetable.failed = False
            days[key] = [[2, "Мат", "", "101", ""]]
            self.assertIn("Идёт 2 пара", await tt.bell_status_text(1))
            days[key] = [[3, "Физика", "", "", ""]]
            self.assertNotIn("Идёт 2 пара", await tt.bell_status_text(1))
            days[key] = [[2]]
            self.assertIn("не опубликовано", await tt.bell_status_text(1))
        self.now = self.now.replace(day=27)
        days["2026-12-27"] = [[2, "Мат", "", "", ""]]
        self.assertIn(bells.JOKE_WEEKEND, await tt.bell_status_text(1))
        storage.favorite_groups.pop(1, None)
        self.assertEqual(await tt.bell_status_text(1), bells.JOKE_WEEKEND)

    async def test_other_groups(self):
        from handlers.logic import timetable as handler
        from services import timetable as tt
        from services.keyboards.timetable import PairsAction

        self.snapshot({"2026-12-24": [[1, "Мат", "", "", ""]]})
        study.groups()["ПИбд-11"] = {"2026-12-24": [[2, "Физика", "", "", ""]]}
        storage.favorite_groups[1] = "ПИбд-12"
        study.change(1, group="ПИбд-12", pairs=True)
        before = study.settings(1)
        for module in (handler, tt):
            self.enterContext(patch.object(module, "now", side_effect=lambda: self.now))
        self.enterContext(patch.object(reputation, "award_timetable_search"))
        self.enterContext(patch.object(handler, "safe_answer", new_callable=AsyncMock))
        self.enterContext(patch.object(handler, "safe_delete", new_callable=AsyncMock))
        send = self.enterContext(
            patch.object(handler, "send_text_menu", new_callable=AsyncMock)
        )
        state = FSMContext(
            storage=MemoryStorage(), key=StorageKey(bot_id=10, chat_id=1, user_id=1)
        )

        async def click(action):
            await handler.process_pairs_action(
                self.callback(action.pack()), action, state
            )
            return send.await_args.args[2].inline_keyboard

        rows = await click(PairsAction(action="group"))
        self.assertEqual(
            [b.text for b in rows[-2]], ["Удалить избранную", "Другие группы"]
        )

        def check_other(rows):
            self.assertEqual(
                [b.text for b in rows[-1]], ["Назад в избранную", "Назад в инструменты"]
            )
            self.assertIsNone(rows[-1][0].icon_custom_emoji_id)
            self.assertFalse(
                {"Избранная", "Удалить избранную", "Другие группы"}
                & {b.text for row in rows for b in row}
            )
            return PairsAction.unpack(rows[-1][0].callback_data)

        async def query(text):
            await handler.process_pairs_query(
                self.callback("x").message.model_copy(update={"text": text}), state
            )
            rows = send.await_args.args[2].inline_keyboard
            check_other(rows)
            return rows

        other = PairsAction.unpack(rows[-2][1].callback_data)
        prompt = await click(other)
        self.assertNotIn("избранную", send.await_args.args[1])
        self.assertEqual(len(prompt), 1)
        back = check_other(prompt)
        await click(back)
        self.assertIn("Мат", send.await_args.args[1])
        await click(other)
        await query("НетТакойГруппы")
        study.groups().update({f"ПИбд-{i}": {} for i in range(20, 35)})
        page = await query("ПИ")
        check_other(await click(PairsAction.unpack(page[-2][-1].callback_data)))
        await click(PairsAction(action="favorite"))
        await click(PairsAction(action="unfavorite"))
        self.assertFalse((await state.get_data())["pick_favorite"])
        await handler.process_pairs_query(
            self.callback("x").message.model_copy(update={"text": "ПИ11"}), state
        )
        results = send.await_args.args[2].inline_keyboard
        check_other(results)
        rows = await click(PairsAction.unpack(results[0][0].callback_data))
        back = check_other(rows)
        self.assertIn("Физика", send.await_args.args[1])
        with patch.object(handler, "edit_text_menu", new_callable=AsyncMock) as edit:
            await click(PairsAction.unpack(rows[0][0].callback_data))
            check_other(edit.await_args.args[2].inline_keyboard)
        same = await query("ПИ12")
        check_other(await click(PairsAction.unpack(same[0][0].callback_data)))
        self.assertEqual(storage.favorite_groups[1], "ПИбд-12")
        self.assertEqual(study.settings(1), before)
        original = study.groups().pop("ПИбд-12")
        check_other(await click(back))
        self.assertEqual(storage.favorite_groups[1], "ПИбд-12")
        study.groups()["ПИбд-12"] = original
        await click(back)
        self.assertIn("Мат", send.await_args.args[1])

    async def test_empty_day_before_night(self):
        from services import timetable as tt
        from data.bells import texts as bells

        days = {}
        self.snapshot(days)
        self.enterContext(patch.object(tt, "now", side_effect=lambda: self.now))
        storage.favorite_groups[1] = "ПИбд-12"
        for day in (24, 26):
            for hour, minute, second in (
                (0, 0, 0),
                (2, 30, 0),
                (5, 59, 59),
                (6, 0, 0),
                (23, 59, 59),
            ):
                self.now = self.now.replace(
                    day=day, hour=hour, minute=minute, second=second
                )
                key = self.now.date().isoformat()
                days[key] = []
                self.assertIn(bells.JOKE_WEEKEND, await tt.bell_status_text(1))
                study.timetable.failed = True
                self.assertIn("не опубликовано", await tt.bell_status_text(1))
                study.timetable.failed = False
                del days[key]
                self.assertIn("не опубликовано", await tt.bell_status_text(1))
                if hour < 6:
                    days[key] = [[1, "Мат", "", "", ""]]
                    self.assertIn(bells.JOKE_NIGHT, await tt.bell_status_text(1))
                    self.assertIn(bells.JOKE_NIGHT, await tt.bell_status_text(2))

    def test_clock_normalization(self):
        self.snapshot({})
        study.change(1, group="ПИбд-12")
        for raw, expected in (
            ("0:00", "00:00"),
            ("8:17", "08:17"),
            ("08:17", "08:17"),
            ("8:17:30", "08:17:30"),
            ("08:17:30", "08:17:30"),
            ("9:59:59", "09:59:59"),
            ("23:59:59", "23:59:59"),
        ):
            self.assertEqual(s.parse_clock(raw), expected)
            self.assertEqual(
                s.timestamp(self.now.date(), raw),
                s.timestamp(self.now.date(), expected),
            )
            for path, read in (
                (("holidays", "holiday_time"), s.settings),
                (("study", "s_summary", "s_clock"), study.settings),
            ):
                d = ui.home()
                self.step(d)
                for action in path:
                    self.step(d, action)
                self.step(d, value=raw)
                self.assertEqual(read(1)["clock"], expected)
                self.assertEqual(
                    d["screen"],
                    "summary_time" if path[-1] == "s_clock" else "holiday_time",
                )
                option = expected in {f"{h:02}:00" for h in range(24)}
                if option:
                    self.assertNotIn("<blockquote>", self.text)
                else:
                    self.assertIn(
                        f"<blockquote>Отправлю в <b>{expected}</b></blockquote>",
                        self.text,
                    )
                self.assertEqual(len(self.rows), 7)
                self.assertNotIn("current", self.actions)
            for editing in (0, 1):
                d = dict(
                    screen="time",
                    day=self.now.date() + timedelta(days=1),
                    version=editing,
                    history=["date"],
                )
                self.assertIsNone(ui.input_value(d, raw, 1))
                self.assertEqual(d["due"], s.timestamp(d["day"], expected))
        for value in (
            "8:1",
            "8:17:3",
            "8:60",
            "8:59:60",
            "24:00",
            "-1:00",
            "0:0",
            "8:07:00.0",
            "008:10",
        ):
            self.assertIsNone(s.parse_clock(value))

    def test_hour_buttons_and_expiry(self):
        for hour, minute, second in (
            (0, 0, 0),
            (8, 0, 0),
            (8, 59, 59),
            (22, 59, 59),
            (23, 0, 0),
            (23, 59, 59),
        ):
            self.now = self.now.replace(hour=hour, minute=minute, second=second)
            for version in (0, 1):
                for delta in (-1, 0, 1):
                    d = dict(
                        screen="time",
                        history=["date"],
                        day=self.now.date() + timedelta(days=delta),
                        version=version,
                    )
                    self.step(d)
                    first = 0 if delta > 0 else hour + 1 if delta == 0 else 24
                    self.assertEqual(
                        {a for a in self.actions if a.startswith("hour")},
                        {f"hour{h}" for h in range(first, 24)},
                    )
        self.now = self.now.replace(hour=8, minute=17, second=29)
        d = ui.home()
        self.step(d)
        self.step(d, "add")
        self.step(d, value="Звонок")
        self.step(d, "today")
        self.assertEqual(self.step(d, value="8:17:29"), "past")
        self.assertEqual(self.step(d, value="08:16"), "past")
        self.step(d, value="8:17:30")
        self.step(d, "period0")
        self.assertIn("08:17:30", self.text)
        self.tick(1)
        self.assertEqual(self.step(d, "save"), "past")
        self.assertEqual(d["screen"], "time")
        self.assertFalse(s.personal(1))
        self.assertEqual(s.load_draft(1)["body"], "Звонок")
        self.tick(3600)
        self.assertEqual(ui.act(1, d, "hour9"), "past")

    def test_template_personal_and_buttons(self):
        item = dict(due=self.due, period=0, body="A&B", entities="[]")
        original = keyboards.get_reminders_keyboard("repeat", "test")
        with (
            patch.dict(t.PERIODS, {0: "Разово"}),
            patch.object(t, "DATE_TIME", "<i>{clock}</i>"),
            patch.object(t, "DETAIL", "{1} {0} {2}"),
        ):
            clock = s.display_clock(s.local(self.due))
            self.assertEqual(s.detail(item), f"Разово <i>{clock}</i> A&amp;B")
            self.assertEqual(keyboards.get_reminders_keyboard("repeat", "test"), original)

    def test_template_study_alerts(self):
        with (
            patch("data.timetable.texts.SLOT", "<b>{number}</b>"),
            patch.object(study.t, "ENTRY", "{details} / <b>{subject}</b>"),
            patch.object(study.t, "DETAIL_FIELDS", {"group": "<i>{value}</i>"}),
        ):
            for kind in ("pairs", "summary"):
                message = study.render_alert(
                    kind, "ПИбд-12", self.now.date(), [[1, "A&B", "", "101", ""]]
                )
                self.assertIn("<b>1</b>\n<i>ПИбд–12</i> / <b>A&amp;B</b>", message)

    def test_holiday_descriptions(self):
        self.assertEqual(set(t.HOLIDAY_FACTS), set(t.HOLIDAYS))
        self.assertEqual(set(t.HOLIDAY_EFFECTS), set(t.HOLIDAYS))
        self.assertEqual(len(t.HOLIDAY_EMOJIS), 10)
        for emoji_id in (
            "5330523175656632877",
            "5195100606250889609",
            "5404573776253825754",
            "5451814216031809603",
            "5451636889717062286",
            "5411383738959405731",
            "5339463150083271333",
            "5244571401070865140",
            "6264734186658075145",
            "5363938656874673963",
        ):
            self.assertIn(
                emoji_id, "".join(t.HOLIDAY_EMOJIS)
            )
        for effect_id in t.HOLIDAY_EFFECTS.values():
            self.assertTrue(effect_id.isdigit())
        self.assertEqual(len(set(t.HOLIDAY_FACTS.values())), len(t.HOLIDAYS))
        self.assertEqual(s.holiday_date("easter", 2025).isoformat(), "2025-04-20")
        self.assertEqual(s.holiday_date("easter", 2026).isoformat(), "2026-04-12")
        self.assertEqual(s.holiday_date("easter", 2027).isoformat(), "2027-05-02")
        self.assertEqual(
            s.holiday_date("maslenitsa", 2027).isoformat(), "2027-03-08"
        )
        self.assertEqual(s.holiday_date("trinity", 2027).isoformat(), "2027-06-20")
        self.assertEqual(s.holiday_date("city_day", 2027).isoformat(), "2027-09-12")
        self.assertEqual(s.holiday_date("university", 2027).isoformat(), "2027-09-18")
        self.assertEqual(
            s.holiday_date("fathers_day", 2027).isoformat(), "2027-10-17"
        )
        self.assertEqual(
            s.holiday_date("mothers_day", 2027).isoformat(), "2027-11-28"
        )
        for code, (_, _, name) in t.HOLIDAYS.items():
            day = s.holiday_date(code, 2027)
            for lead in (0, 1, 3, 7):
                now = s.local(s.timestamp(day - timedelta(days=lead), "09:00"))
                text = s.notification(s.HOLIDAY, dict(code=code, year=2027), now)
                left = {0: t.TODAY, 1: "1 день", 3: "3 дня", 7: "7 дней"}[lead]
                icon = next(
                    icon for icon in t.HOLIDAY_EMOJIS if text.startswith(icon + " ")
                )
                self.assertEqual(
                    text,
                    f"{icon} <b>{name}</b> "
                    "<tg-emoji emoji-id='5368446233641787523'>🎉</tg-emoji> "
                    f"{day:%d.%m.%Y}\n\n"
                    f"<blockquote>{t.HOLIDAY_FACTS[code]}</blockquote>\n\n"
                    + (t.DAYS_LEFT.format(left) if lead else left),
                )
                self.assertLess(len(text), 4096)
