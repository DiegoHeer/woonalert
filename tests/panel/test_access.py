import re
from collections.abc import Iterator

import pytest
from django.contrib.auth.models import User
from django.urls import URLPattern, get_resolver

from panel.access import OPEN
from tests.panel.conftest import text_of

pytestmark = pytest.mark.django_db

EXAMPLES = {"code": "rijnmond", "provider_id": "pocket-id"}


def addresses(resolver, start: str = "/", space: str = "") -> Iterator[tuple[str, str]]:
    for pattern in resolver.url_patterns:
        path = start + example(str(pattern.pattern))
        if isinstance(pattern, URLPattern):
            yield path, f"{space}{pattern.name}"
        else:
            yield from addresses(pattern, path, f"{pattern.namespace}:" if pattern.namespace else space)


def example(route: str) -> str:
    if "(?P" in route:
        return "1/"
    return re.sub(r"<(?:\w+:)?(\w+)>", lambda found: EXAMPLES.get(found[1], "1"), route.strip("^$"))


ADDRESSES = [path for path, name in addresses(get_resolver()) if name not in OPEN]


def test_all_pages_are_in_the_list():
    assert {"/", "/people/", "/homes/", "/check/rijnmond/", "/old/login/"} <= set(ADDRESSES)


@pytest.mark.parametrize("path", ADDRESSES)
@pytest.mark.parametrize("signed_in", [False, True])
def test_only_an_admin_gets_in(client, path, signed_in):
    if signed_in:
        client.force_login(User.objects.create_user("stranger"))
    for answer in (client.get(path), client.post(path)):
        assert answer.status_code == 302 and answer.url.startswith("/login/?next=")


def test_logging_out_ends_on_an_open_page(panel):
    page = panel.post("/logout/", follow=True)
    assert page.redirect_chain == [("/logged-out/", 302)] and "You are logged out" in text_of(page)
    assert panel.get("/").status_code == 302


def test_logging_out_needs_a_click(panel):
    assert panel.get("/logout/").status_code == 405
    assert panel.get("/").status_code == 200


@pytest.mark.parametrize("path", ["/accounts/3rdparty/login/cancelled/", "/accounts/3rdparty/login/error/"])
def test_a_stopped_login_does_not_start_again(client, path):
    assert 'href="/login/"' in text_of(client.get(path))


def test_unknown_page(panel, settings):
    settings.DEBUG = False
    page = panel.get("/nowhere/")
    assert page.status_code == 404 and "does not exist" in text_of(page)


def test_logging_out_after_the_session_ended_does_not_ask_to_sign_in(client):
    assert client.post("/logout/").url == "/logged-out/"
