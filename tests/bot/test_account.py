from types import SimpleNamespace

import pytest
from asgiref.sync import async_to_sync
from django.core.management import CommandError, call_command
from telegram.error import InvalidToken, NetworkError

from bot import account as accounts
from bot.account import Account, TokenRefused, account, connect
from bot.jobs import restart_on_new_token
from bot.management.commands import runbot
from bot.notify import send_text
from config.env import env
from config.logs import hide_token

pytestmark = pytest.mark.django_db

TOKEN = "123:abc-DEF_4"


@pytest.fixture(autouse=True)
def nothing_in_the_settings(monkeypatch) -> None:
    monkeypatch.setattr(env, "telegram_bot_token", "")
    monkeypatch.setattr(env, "telegram_bot_name", "")


@pytest.fixture
def telegram_says(monkeypatch):
    def answer(result: str | Exception) -> None:
        async def name_of(_token: str) -> str:
            if isinstance(result, Exception):
                raise result
            return result

        monkeypatch.setattr(accounts, "_name_at_telegram", name_of)

    return answer


def test_no_bot_at_first():
    assert account() is None
    assert send_text(1, "hello") is False


def test_connect_keeps_the_token_and_the_name(telegram_says):
    telegram_says("my_homes_bot")
    connect(f" {TOKEN}\n")
    assert account() == Account(TOKEN, "my_homes_bot", from_settings=False)
    telegram_says("other_bot")
    connect("456:other")
    assert account() == Account("456:other", "other_bot", from_settings=False)


def test_the_settings_win(telegram_says, monkeypatch):
    telegram_says("my_homes_bot")
    connect(TOKEN)
    monkeypatch.setattr(env, "telegram_bot_token", "1:settings")
    monkeypatch.setattr(env, "telegram_bot_name", "settings_bot")
    assert account() == Account("1:settings", "settings_bot", from_settings=True)


@pytest.mark.parametrize("text", ["", "hello", "123:abc/../x", "123:abc def", "@my_homes_bot"])
def test_a_text_that_is_no_token_never_goes_to_telegram(telegram_says, text):
    telegram_says(AssertionError("asked Telegram"))
    with pytest.raises(TokenRefused, match="does not look like a token"):
        connect(text)


@pytest.mark.parametrize(
    ("error", "text"), [(InvalidToken(), "does not know this token"), (NetworkError("x"), "could not be reached")]
)
def test_a_bad_answer_saves_nothing(telegram_says, error, text):
    telegram_says(error)
    with pytest.raises(TokenRefused, match=text):
        connect(TOKEN)
    assert account() is None


def test_the_logs_hide_a_token_from_the_panel(telegram_says):
    telegram_says(NetworkError("x"))
    with pytest.raises(TokenRefused):
        connect("987:never-saved")
    assert (
        hide_token("https://api.telegram.org/bot987:never-saved/getMe") == "https://api.telegram.org/bot<token>/getMe"
    )


class Restarted(Exception):
    pass


@pytest.fixture
def bot_process(monkeypatch):
    """The bot process, with each wait and each start noted instead of done."""
    seen = {"beats": 0, "waits": 0}

    def restart() -> None:
        raise Restarted

    monkeypatch.setattr(runbot, "restart", restart)
    monkeypatch.setattr(runbot, "beat", lambda: seen.update(beats=seen["beats"] + 1))
    return seen


def after_a_wait(monkeypatch, seen, action) -> None:
    def sleep(_seconds: float) -> None:
        seen["waits"] += 1
        if seen["waits"] == 2:
            action()

    monkeypatch.setattr(runbot, "sleep", sleep)


def test_the_bot_waits_for_a_token_and_stays_healthy(bot_process, telegram_says, monkeypatch):
    telegram_says("my_homes_bot")
    after_a_wait(monkeypatch, bot_process, lambda: connect(TOKEN))
    started = []
    monkeypatch.setattr(runbot, "run", lambda app: started.append(app.bot.token))
    call_command("runbot")
    assert started == [TOKEN] and bot_process == {"beats": 2, "waits": 2}


def test_a_saved_token_that_telegram_refuses_waits_for_a_new_one(bot_process, telegram_says, monkeypatch):
    def refuse(_app) -> None:
        raise InvalidToken

    telegram_says("my_homes_bot")
    connect(TOKEN)
    after_a_wait(monkeypatch, bot_process, lambda: connect("456:new"))
    monkeypatch.setattr(runbot, "run", refuse)
    with pytest.raises(Restarted):
        call_command("runbot")
    assert bot_process == {"beats": 0, "waits": 2}  # without a heartbeat, /healthz tells that the bot is away


def test_a_refused_token_from_the_settings_stops_the_container(bot_process, monkeypatch):
    def refuse(_app) -> None:
        raise InvalidToken

    monkeypatch.setattr(env, "telegram_bot_token", "1:settings")
    monkeypatch.setattr(runbot, "run", refuse)
    with pytest.raises(CommandError, match="TELEGRAM_BOT_TOKEN"):
        call_command("runbot")


def test_a_new_token_starts_the_bot_again(bot_process, telegram_says, monkeypatch):
    telegram_says("my_homes_bot")
    connect(TOKEN)
    monkeypatch.setattr(runbot, "run", lambda app: connect("456:new"))
    with pytest.raises(Restarted):
        call_command("runbot")


@pytest.mark.parametrize(("token", "stops"), [(TOKEN, 0), ("456:new", 1)])
def test_the_running_bot_looks_for_a_new_token(telegram_says, token, stops):
    telegram_says("my_homes_bot")
    connect(token)
    stopped = []
    app = SimpleNamespace(stop_running=lambda: stopped.append(1))
    async_to_sync(restart_on_new_token)(SimpleNamespace(bot=SimpleNamespace(token=TOKEN), application=app))
    assert len(stopped) == stops
