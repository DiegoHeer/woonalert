import pytest
from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.management import call_command

from config.env import env
from config.passwords import code_is_needed, count_wrong_try, is_setup_code, setup_code, setup_is_open, too_many_tries

pytestmark = pytest.mark.django_db

PASSWORD = "long enough 1"


@pytest.fixture(autouse=True)
def no_login_server(monkeypatch, settings) -> None:
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # fast
    monkeypatch.setattr(env, "oidc_server_url", "")
    monkeypatch.setattr(env, "oidc_client_id", "")
    cache.clear()


@pytest.mark.parametrize("name", ["oidc_server_url", "oidc_client_id"])
def test_a_half_filled_login_server_keeps_setup_closed(monkeypatch, name):
    monkeypatch.setattr(env, name, "x")
    assert env.uses_login_server and not setup_is_open()


def test_setup_is_open_until_an_admin_has_a_password():
    User.objects.create_superuser("from-oidc")
    User.objects.create_user("no-admin", password=PASSWORD)
    assert setup_is_open()
    User.objects.create_superuser("admin", password=PASSWORD)
    assert not setup_is_open()


@pytest.mark.parametrize(
    ("url", "needed"),
    [
        ("http://localhost:8000", False),
        ("http://127.0.0.1:8000", False),
        ("https://woonalert.example.com", True),
        ("http://192.168.1.10:8000", True),
        ("https://localhost.example.com", True),
    ],
)
def test_only_this_computer_needs_no_code(monkeypatch, url, needed):
    monkeypatch.setattr(env, "app_url", url)
    assert code_is_needed() is needed


def test_the_code_follows_the_secret_key(settings):
    settings.SECRET_KEY = "one"
    code = setup_code()
    assert len(code) >= 12 and code == setup_code()
    assert is_setup_code(f" {code}\n") and not is_setup_code("") and not is_setup_code("é")
    settings.SECRET_KEY = "two"
    assert not is_setup_code(code)


def test_ten_wrong_tries_is_the_limit():
    for _ in range(9):
        count_wrong_try()
    assert not too_many_tries()
    count_wrong_try()
    assert too_many_tries()


def test_a_count_that_ends_at_the_same_moment_is_no_error(monkeypatch):
    monkeypatch.setattr(cache, "add", lambda *args: False)  # it was still there, and incr finds nothing
    count_wrong_try()
    assert not too_many_tries()


def test_the_log_shows_the_code_only_while_setup_is_open(monkeypatch, capsys):
    monkeypatch.setattr(env, "app_url", "https://woonalert.example.com")
    call_command("show_setup_code")
    shown = capsys.readouterr().out
    assert "https://woonalert.example.com/setup/" in shown and setup_code() in shown
    User.objects.create_superuser("admin", password=PASSWORD)
    call_command("show_setup_code")
    assert capsys.readouterr().out == ""


def test_the_log_shows_no_code_when_none_is_needed(monkeypatch, capsys):
    monkeypatch.setattr(env, "app_url", "http://localhost:8000")
    call_command("show_setup_code")
    shown = capsys.readouterr().out
    assert "http://localhost:8000/setup/" in shown and setup_code() not in shown
