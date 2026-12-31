from urllib.parse import parse_qs, urlsplit

import pytest
from allauth.socialaccount.providers.openid_connect.views import OpenIDConnectOAuth2Adapter
from django.contrib.auth.models import User
from django.template.loader import render_to_string
from django.urls import reverse

from config.env import env

pytestmark = pytest.mark.django_db

ADMIN = "admin@example.com"


@pytest.fixture(autouse=True)
def pocket_id(monkeypatch) -> dict:
    """What Pocket ID says about the person who signs in."""
    person = {"sub": "1", "email": ADMIN, "email_verified": True, "preferred_username": "admin"}
    monkeypatch.setattr(env, "oidc_client_id", "test")
    monkeypatch.setattr(env, "admin_emails", f"other@example.com, {ADMIN}")
    server = {f"{name}_endpoint": f"https://id.example.com/{name}" for name in ("authorization", "token")}
    monkeypatch.setattr(OpenIDConnectOAuth2Adapter, "openid_config", server)
    monkeypatch.setattr(OpenIDConnectOAuth2Adapter, "get_access_token_data", lambda *a, **k: {"access_token": "x"})
    monkeypatch.setattr(OpenIDConnectOAuth2Adapter, "_fetch_user_info", lambda *a: person)
    return person


def sign_in(client):
    to_provider = client.get("/login/?next=/people/new/", follow=False)
    to_provider = client.get(to_provider.url)
    question = parse_qs(urlsplit(to_provider.url).query)
    assert question["code_challenge_method"] == ["S256"]
    callback = reverse("openid_connect_callback", args=["pocket-id"])
    return client.get(callback, {"code": "x", "state": question["state"][0]})


def test_anonymous_goes_to_pocket_id(client):
    assert client.get("/").url == "/login/?next=/"
    to_provider = client.get("/login/?next=/")
    assert client.get(to_provider.url).url.startswith("https://id.example.com/authorization?")


def test_listed_email_becomes_admin(client, pocket_id):
    pocket_id["email"] = ADMIN.upper()
    assert sign_in(client).url == "/people/new/"
    assert client.get("/").status_code == 200
    assert User.objects.get().is_superuser


def test_same_person_can_sign_in_again_also_with_a_new_account(client, pocket_id):
    sign_in(client)
    client.logout()
    sign_in(client)
    client.logout()
    pocket_id["sub"] = "2"
    sign_in(client)
    assert client.get("/").status_code == 200
    assert User.objects.count() == 1


@pytest.mark.parametrize("person", [{"email": "stranger@example.com"}, {"email_verified": False}, {"email": None}])
def test_other_people_are_refused_without_a_user(client, pocket_id, person):
    pocket_id.update(person)
    answer = sign_in(client)
    assert answer.status_code == 403
    assert "no access" in answer.content.decode()
    assert client.get("/").status_code == 302
    assert not User.objects.exists()


@pytest.mark.parametrize("page", ["panel/refused.html", "socialaccount/authentication_error.html"])
def test_login_problems_name_no_brand(page):
    text = render_to_string(page)
    assert "login server" in text
    assert "Pocket ID" not in text


def test_callback_address_never_changes():
    """Every install has this address in its login server."""
    callback = reverse("openid_connect_callback", args=["pocket-id"])
    assert callback == "/accounts/oidc/pocket-id/login/callback/"


def test_removed_email_loses_access_at_next_login(client, monkeypatch):
    sign_in(client)
    monkeypatch.setattr(env, "admin_emails", "other@example.com")
    assert sign_in(client).status_code == 403
    assert not User.objects.get().is_superuser
    assert client.get("/").status_code == 302


def test_empty_list_lets_nobody_in(client, pocket_id, monkeypatch):
    monkeypatch.setattr(env, "admin_emails", "")
    pocket_id["email"] = ""
    assert sign_in(client).status_code == 403


@pytest.mark.parametrize("page", ["/login/", "/accounts/login/"])
def test_password_login_is_off_in_production(client, page):
    User.objects.create_superuser("root", ADMIN, "secret")
    client.post(page, {"username": "root", "login": "root", "password": "secret"})
    assert client.get("/").status_code == 302


def test_password_login_works_for_development_without_pocket_id(client, settings, monkeypatch):
    settings.DEBUG = True
    monkeypatch.setattr(env, "oidc_client_id", "")
    User.objects.create_superuser("root", ADMIN, "secret")
    client.post("/login/", {"username": "root", "password": "secret"})
    assert client.get("/").status_code == 200


def test_removed_admin_is_out_within_half_a_day(client):
    sign_in(client)
    assert client.session.get_expiry_age() <= 12 * 60 * 60
