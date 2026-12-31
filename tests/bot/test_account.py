from types import SimpleNamespace

import pytest
from asgiref.sync import async_to_sync
from django.core.management import CommandError, call_command
from telegram.error import InvalidToken, NetworkError

from bot import connect as connecting
from bot.account import Account, account
from bot.app import CONNECTED
from bot.connect import TokenRefused, connect
from bot.jobs import NEW_TOKEN, restart_on_new_token
from bot.management.commands import runbot
from bot.notify import send_text
from config.env import env
from config.logs import hide_token
from people.models import Person
from tests.bot.conftest import add_person

pytestmark = pytest.mark.django_db

TOKEN = "12345:abc-DEF_4567890123456"
NEXT_TOKEN = "12345:new-DEF_4567890123456"
OTHER_BOT = "67890:abc-DEF_4567890123456"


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

        monkeypatch.setattr(connecting, "_name_at_telegram", name_of)

    return answer


def test_no_bot_at_first():
    assert account() is None
    assert send_text(1, "hello") is False


def test_connect_keeps_the_token_and_the_name(telegram_says):
    telegram_says("my_homes_bot")
    connect(f" {TOKEN}\n")
    assert account() == Account(TOKEN, "my_homes_bot", from_settings=False)
    telegram_says("other_bot")
    connect(OTHER_BOT)
    assert account() == Account(OTHER_BOT, "other_bot", from_settings=False)


def test_the_settings_win(telegram_says, monkeypatch):
    telegram_says("my_homes_bot")
    connect(TOKEN)
    monkeypatch.setattr(env, "telegram_bot_token", "1:settings")
    monkeypatch.setattr(env, "telegram_bot_name", "settings_bot")
    assert account() == Account("1:settings", "settings_bot", from_settings=True)


@pytest.mark.parametrize(
    "text", ["", "hello", "1:0", "12345:abc-DEF_45678/../90123456", "12345:abc-DEF_45678 90123456", "@my_homes_bot"]
)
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
        connect("98765:never-saved-0123456789")
    assert (
        hide_token("https://api.telegram.org/bot98765:never-saved-0123456789/getMe")
        == "https://api.telegram.org/bot<token>/getMe"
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


@pytest.mark.parametrize("next_token", [NEXT_TOKEN, TOKEN])  # Telegram can also be wrong for a moment
def test_a_saved_token_that_telegram_refuses_waits_for_the_admin(bot_process, telegram_says, monkeypatch, next_token):
    def refuse(_app) -> None:
        raise InvalidToken

    telegram_says("my_homes_bot")
    connect(TOKEN)
    seen_refused = []
    after_a_wait(monkeypatch, bot_process, lambda: (seen_refused.append(account().refused), connect(next_token)))
    monkeypatch.setattr(runbot, "run", refuse)
    with pytest.raises(Restarted):
        call_command("runbot")
    assert seen_refused == [True] and account() == Account(next_token, "my_homes_bot", from_settings=False)
    assert bot_process == {"beats": 2, "waits": 2}


def test_another_bot_forgets_the_chats_and_keeps_the_people(telegram_says):
    telegram_says("my_homes_bot")
    person = add_person()
    connect(TOKEN)
    connect(NEXT_TOKEN)
    person.refresh_from_db()
    assert person.chat_id
    connect(OTHER_BOT)
    person = Person.objects.get()
    assert person.chat_id is None and person.active and person.municipalities == ["Rotterdam"]


def test_a_refused_token_from_the_settings_stops_the_container(bot_process, monkeypatch):
    def refuse(_app) -> None:
        raise InvalidToken

    monkeypatch.setattr(env, "telegram_bot_token", "1:settings")
    monkeypatch.setattr(runbot, "run", refuse)
    with pytest.raises(CommandError, match="TELEGRAM_BOT_TOKEN"):
        call_command("runbot")


@pytest.mark.parametrize("error", [None, InvalidToken()])  # the old token is refused once more while the bot stops
def test_a_new_token_starts_the_bot_again(bot_process, telegram_says, monkeypatch, error):
    def stop_for_a_new_token(app) -> None:
        app.bot_data |= {CONNECTED: True, NEW_TOKEN: True}
        if error:
            raise error

    telegram_says("my_homes_bot")
    connect(TOKEN)
    monkeypatch.setattr(runbot, "run", stop_for_a_new_token)
    with pytest.raises(Restarted):
        call_command("runbot")
    assert not account().refused


@pytest.mark.parametrize("error", [None, InvalidToken()])
def test_a_normal_stop_does_not_start_again(bot_process, telegram_says, monkeypatch, error):
    def stop(app) -> None:
        app.bot_data[CONNECTED] = True
        if error:
            raise error

    telegram_says("my_homes_bot")
    connect(TOKEN)
    monkeypatch.setattr(runbot, "run", stop)
    call_command("runbot")
    assert not account().refused


@pytest.mark.parametrize(("token", "stops"), [(TOKEN, 0), (NEXT_TOKEN, 1)])
def test_the_running_bot_looks_for_a_new_token(telegram_says, token, stops):
    telegram_says("my_homes_bot")
    connect(token)
    stopped = []
    app = SimpleNamespace(stop_running=lambda: stopped.append(1), bot_data={})
    async_to_sync(restart_on_new_token)(SimpleNamespace(bot=SimpleNamespace(token=TOKEN), application=app))
    assert len(stopped) == len(app.bot_data) == stops
