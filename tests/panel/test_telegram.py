import pytest

from bot import connect as connecting
from bot.account import account
from bot.connect import connect
from bot.models import SavedBot
from config.env import env
from people.models import Person
from tests.panel.conftest import text_of

pytestmark = pytest.mark.django_db

TOKEN = "12345:abc-DEF_4567890123456"


@pytest.fixture
def no_bot(monkeypatch, panel):
    async def name_of(_token: str) -> str:
        return "my_homes_bot"

    monkeypatch.setattr(connecting, "_name_at_telegram", name_of)
    monkeypatch.setattr(env, "telegram_bot_token", "")
    monkeypatch.setattr(env, "telegram_bot_name", "")
    return panel


def test_without_a_bot_the_start_page_asks_for_the_token(no_bot):
    page = no_bot.get("/", follow=True)
    assert page.redirect_chain == [("/telegram/", 302)] and "@BotFather" in text_of(page)


def test_paste_the_token(no_bot):
    page = no_bot.post("/telegram/", {"token": TOKEN}, follow=True)
    assert page.redirect_chain == [("/", 302)] and "Connected to @my_homes_bot" in text_of(page)
    assert account().token == TOKEN


def test_a_wrong_token_stays_on_the_page(no_bot):
    page = no_bot.post("/telegram/", {"token": "hello"})
    assert page.status_code == 200 and "does not look like a token" in text_of(page)


def test_the_page_never_shows_the_saved_token(no_bot):
    connect(TOKEN)
    page = text_of(no_bot.get("/telegram/"))
    assert "@my_homes_bot" in page and "new invite link" in page and TOKEN not in page
    assert 'href="/telegram/"' in text_of(no_bot.get("/people/"))


def test_an_invite_needs_a_bot(no_bot):
    page = text_of(no_bot.post("/people/new/", {"name": "Anna", "language": "en"}, follow=True))
    assert "connect your Telegram bot first" in page and Person.objects.exists()
    connect(TOKEN)
    anna = Person.objects.get()
    page = text_of(no_bot.post(f"/people/{anna.pk}/invite/", follow=True))
    assert "https://t.me/my_homes_bot?start=" in page


def test_a_token_in_the_settings_cannot_change_here(panel):
    assert 'href="/telegram/"' not in text_of(panel.get("/people/"))
    assert "TELEGRAM_BOT_TOKEN" in text_of(panel.get("/telegram/"))
    page = panel.post("/telegram/", {"token": TOKEN})
    assert page.status_code == 200 and 'name="token"' not in text_of(page)
    assert account().from_settings


def test_the_panel_tells_that_telegram_refused_the_token(no_bot):
    connect(TOKEN)
    assert no_bot.get("/").status_code == 200
    SavedBot.objects.update(refused=True)
    page = no_bot.get("/", follow=True)
    assert page.redirect_chain == [("/telegram/", 302)] and "Telegram refused the token" in text_of(page)
    assert no_bot.post("/telegram/", {"token": TOKEN}, follow=True).redirect_chain == [("/", 302)]
