import asyncio
import json
from collections.abc import Callable
from decimal import Decimal
from itertools import count
from typing import Any

import pytest
from asgiref.sync import async_to_sync, sync_to_async
from telegram import Update
from telegram.request import HTTPXRequest

from bot.app import build_app
from config.env import env
from homes.models import Home, Match
from people.models import Person, Place
from sites.base import Allocation, HomeData

CHAT = 1001


class FakeTelegram:
    """Records what the bot sends. `failures` maps a chat id, and `refused` a method, to (status, answer)."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.failures: dict[int, tuple[int, dict]] = {}
        self.refused: dict[str, tuple[int, dict]] = {}

    async def do_request(self, _request, url, method, request_data=None, **_timeouts) -> tuple[int, bytes]:
        name = url.rsplit("/", 1)[-1]
        parameters = request_data.parameters if request_data else {}
        failure = self.refused.get(name) or self.failures.get(parameters.get("chat_id"))
        if failure:
            return failure[0], json.dumps({"ok": False} | failure[1]).encode()
        self.calls.append((name, parameters))
        return 200, json.dumps({"ok": True, "result": self._result(name, parameters)}).encode()

    def sent(self, chat_id: int = CHAT) -> list[dict[str, Any]]:
        shown = ("sendMessage", "editMessageText", "editMessageReplyMarkup")
        return [parameters for name, parameters in self.calls if name in shown and parameters["chat_id"] == chat_id]

    @staticmethod
    def _result(name: str, parameters: dict) -> Any:
        if name == "getMe":
            return {"id": 1, "is_bot": True, "first_name": "Test", "username": "test_bot"}
        if name in ("sendMessage", "editMessageText", "editMessageReplyMarkup"):
            chat = {"id": parameters["chat_id"], "type": "private"}
            return {"message_id": 1, "date": 0, "chat": chat, "text": "sent"}
        return True


class Phone:
    """One chat with the bot, as a person sees it."""

    def __init__(self, telegram: FakeTelegram, chat_id: int = CHAT) -> None:
        self.telegram, self.chat_id, self.numbers = telegram, chat_id, count(1)

    def say(self, text: str) -> str:
        entities = [{"type": "bot_command", "offset": 0, "length": len(text.split()[0])}] if text[0] == "/" else []
        self._receive({"message": self._message(text) | {"entities": entities}})
        return self.text

    def tap(self, data: str) -> str:
        callback = {"id": "1", "from": self._user(), "chat_instance": "1", "data": data}
        self._receive({"callback_query": callback | {"message": self._message("old")}})
        return self.text

    def send_location(self, latitude: float, longitude: float, title: str = "") -> str:
        self._receive({"message": self._located(latitude, longitude, title)})
        return self.text

    def move_live_location(self, latitude: float, longitude: float) -> str:
        self._receive({"edited_message": self._located(latitude, longitude, "") | {"edit_date": 1_800_000_060}})
        return self.text

    @property
    def text(self) -> str:
        sent = self.telegram.sent(self.chat_id)
        return sent[-1].get("text", "") if sent else ""

    @property
    def buttons(self) -> dict[str, str]:
        rows = self.telegram.sent(self.chat_id)[-1].get("reply_markup", {}).get("inline_keyboard", [])
        return {button.get("callback_data", button.get("url")): button["text"] for row in rows for button in row}

    def _receive(self, content: dict) -> None:
        async def process() -> None:
            app = build_app("1:test")
            await app.initialize()
            await app.process_update(Update.de_json({"update_id": next(self.numbers)} | content, app.bot))
            await asyncio.gather(*asyncio.all_tasks() - {asyncio.current_task()})  # what runs without blocking
            await app.shutdown()

        async_to_sync(process)()

    def _located(self, latitude: float, longitude: float, title: str) -> dict:
        location = {"latitude": latitude, "longitude": longitude}
        venue = {"venue": {"location": location, "title": title, "address": ""}} if title else {}
        message = {name: value for name, value in self._message("").items() if name != "text"}
        return message | {"location": location} | venue

    def _user(self) -> dict:
        return {"id": self.chat_id, "is_bot": False, "first_name": "Test"}

    def _message(self, text: str) -> dict:
        chat = {"id": self.chat_id, "type": "private"}
        return {"message_id": 1, "date": 1_800_000_000, "chat": chat, "from": self._user(), "text": text}


@pytest.fixture
def telegram(monkeypatch) -> FakeTelegram:
    fake = FakeTelegram()
    monkeypatch.setattr("bot.handlers.in_background", sync_to_async)  # another thread cannot see the test database
    monkeypatch.setattr(env, "telegram_bot_token", "1:test")
    monkeypatch.setattr(env, "telegram_bot_name", "test_bot")
    monkeypatch.setattr(
        HTTPXRequest, "do_request", lambda request, *args, **options: fake.do_request(request, *args, **options)
    )
    return fake


@pytest.fixture
def phone(telegram) -> Phone:
    return Phone(telegram)


@pytest.fixture
def person(db) -> Person:
    return add_person()


def add_person(chat_id: int | None = CHAT, **changes) -> Person:
    values = {"name": "Test", "municipalities": ["Rotterdam"], "setup_done": True, "income": 45_000, "birth_year": 1990}
    return Person.objects.create(chat_id=chat_id, **values | changes)


def add_place(person: Person, kind: str = "work", **changes) -> Place:
    values = {"address": "Coolsingel 40, 3011AD Rotterdam", "latitude": 51.92272076, "longitude": 4.47920127}
    return Place.objects.create(person=person, kind=kind, **values | changes)


@pytest.fixture
def add_home(db) -> Callable[..., Home]:
    numbers = count(1)

    def add(**changes) -> Home:
        number = next(numbers)
        values = {
            "site": "rijnmond",
            "external_id": str(number),
            "url": f"https://example.com/{number}",
            "address": f"Voorbeeldstraat {number}",
            "place": "Rotterdam",
            "municipality": "Rotterdam",
            "rent": Decimal("959.71"),
            "bedrooms": 2,
            "allocation": Allocation.LOTTERY,
        }
        online = changes.pop("online", True)
        return Home.objects.create(**Home.values_from(HomeData(**values | changes)), online=online)

    return add


def add_match(person: Person, home: Home, **changes) -> Match:
    return Match.objects.create(person=person, home=home, **{"fits": True} | changes)
