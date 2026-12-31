import pytest
from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured

from config import login
from config.env import env
from config.passwords import setup_code, setup_is_open
from tests.panel.conftest import text_of

pytestmark = pytest.mark.django_db

PASSWORD = "long enough 1"
FORM = {"username": "admin", "password1": PASSWORD, "password2": PASSWORD}
ON_THE_INTERNET = "https://woonalert.example.com"


@pytest.fixture(autouse=True)
def new_install(monkeypatch, settings) -> None:
    settings.DEBUG = False
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # fast
    monkeypatch.setattr(env, "oidc_server_url", "")
    monkeypatch.setattr(env, "oidc_client_id", "")
    monkeypatch.setattr(env, "app_url", "http://localhost:8000")
    monkeypatch.setattr(env, "telegram_bot_token", "1:test")
    cache.clear()


@pytest.fixture
def admin() -> User:
    return User.objects.create_superuser("admin", password=PASSWORD)


def log_in(client, password: str = PASSWORD, page: str = "/login/"):
    return client.post(page, {"username": "admin", "password": password})


def test_a_new_install_goes_to_setup(client):
    page = client.get("/", follow=True)
    assert page.redirect_chain[-1] == ("/setup/", 302)
    assert 'value="admin"' in text_of(page) and 'name="code"' not in text_of(page)


def test_setup_makes_one_admin_and_logs_in(client):
    assert client.post("/setup/", FORM).url == "/"
    assert client.get("/").status_code == 200
    admin = User.objects.get()
    assert admin.is_superuser and admin.is_staff and admin.check_password(PASSWORD)


def test_setup_closes_after_the_first_admin(client, admin):
    for answer in (client.get("/setup/"), client.post("/setup/", FORM | {"username": "second"})):
        assert answer.status_code == 302 and answer.url == "/login/"
    assert User.objects.get() == admin


def test_setup_is_checked_again_when_it_saves(client, monkeypatch):
    """Two people can send the form at the same moment."""
    answers = iter([True, False])
    monkeypatch.setattr(login, "setup_is_open", lambda: next(answers))
    assert client.post("/setup/", FORM).url == "/login/"
    assert not User.objects.exists()


def test_setup_on_the_internet_needs_the_code(client, monkeypatch):
    monkeypatch.setattr(env, "app_url", ON_THE_INTERNET)
    assert 'name="code"' in text_of(client.get("/setup/"))
    for wrong in ({}, {"code": "wrong"}):
        page = client.post("/setup/", FORM | wrong)
        assert page.status_code == 200 and "code" in page.context["form"].errors
    assert not User.objects.exists()
    assert client.post("/setup/", FORM | {"code": f" {setup_code()} "}).url == "/"
    assert User.objects.get().is_superuser


@pytest.mark.parametrize("password", ["short1", "1234567890", "password123"])
def test_a_weak_password_is_refused(client, password):
    page = client.post("/setup/", FORM | {"password1": password, "password2": password})
    assert page.status_code == 200 and page.context["form"].errors
    assert not User.objects.exists()


def test_a_name_from_the_login_server_is_taken(client):
    User.objects.create_superuser("admin")
    page = client.post("/setup/", FORM)
    assert page.status_code == 200 and "already exists" in text_of(page)
    assert setup_is_open()


def test_log_in_with_the_password(client, admin):
    assert "enter a correct" in text_of(log_in(client, "wrong"))
    assert client.get("/").status_code == 302
    assert log_in(client).url == "/"
    assert client.get("/").status_code == 200


@pytest.mark.parametrize(("wanted", "opened"), [("https://evil.example/", "/"), ("/people/", "/people/")])
def test_login_stays_on_the_panel(client, admin, wanted, opened):
    assert log_in(client, page=f"/login/?next={wanted}").url == opened


def test_ten_wrong_passwords_close_the_login(client, admin):
    for _ in range(10):
        assert log_in(client, "wrong").status_code == 200
    page = log_in(client)
    assert page.status_code == 429 and "Wait five minutes" in text_of(page)
    assert client.get("/").status_code == 302


def test_ten_wrong_codes_close_the_setup(client, monkeypatch):
    monkeypatch.setattr(env, "app_url", ON_THE_INTERNET)
    for _ in range(10):
        assert client.post("/setup/", FORM | {"code": "wrong"}).status_code == 200
    page = client.post("/setup/", FORM | {"code": setup_code()})
    assert page.status_code == 429 and "Wait five minutes" in text_of(page)
    assert not User.objects.exists()


def test_a_weak_password_is_no_wrong_try(client):
    for _ in range(11):
        assert client.post("/setup/", FORM | {"password2": "other"}).status_code == 200
    assert client.post("/setup/", FORM).url == "/"


def test_a_login_server_turns_passwords_off(client, admin, monkeypatch):
    monkeypatch.setattr(env, "oidc_server_url", "https://id.example.com")
    monkeypatch.setattr(env, "oidc_client_id", "woonalert")
    for answer in (client.get("/login/"), log_in(client)):
        assert answer.url.startswith("/accounts/oidc/pocket-id/login/")
    assert client.get("/setup/").url == client.post("/setup/", FORM).url == "/login/"
    assert client.get("/").status_code == 302


@pytest.mark.parametrize(
    ("setting", "missing"), [("oidc_client_id", "OIDC_SERVER_URL"), ("oidc_server_url", "OIDC_CLIENT_ID")]
)
def test_a_half_filled_login_server_says_what_is_missing(client, admin, monkeypatch, setting, missing):
    monkeypatch.setattr(env, setting, "https://id.example.com")
    with pytest.raises(ImproperlyConfigured, match=f"Set {missing}"):
        log_in(client)
    assert client.get("/setup/").url == "/login/"
