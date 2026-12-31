import re

import pytest

from tests.e2e.conftest import App, Browser, wait_until

pytestmark = pytest.mark.e2e

PASSWORD = "long enough 1"


def test_new_install_gets_a_password_and_a_bot_in_the_browser():
    app, browser = App("password-app"), Browser("http://panel.test:18003")
    assert app.wait_healthy()
    code = re.search(r"Setup code: (\w+)", app.logs())[1]
    new_password = {"password1": PASSWORD, "password2": PASSWORD}

    assert browser.get("/").url.path == "/setup/"
    assert browser.submit("/setup/", username="admin", code="wrong", **new_password).url.path == "/setup/"
    assert browser.submit("/setup/", username="admin", code=code, **new_password).url.path == "/telegram/"

    assert "does not look like a token" in browser.submit("/telegram/", token="hello").text
    page = browser.submit("/telegram/", token="70000:new-install-0123456789")
    assert page.url.path == "/" and "Connected to @e2e_bot" in page.text
    assert wait_until(lambda: "Application started" in app.logs(), seconds=20)
    page = browser.submit("/people/new/", name="Anna", language="en")
    assert "https://t.me/e2e_bot?start=" in page.text

    browser.submit("/telegram/", token="70000:other-token-0123456789")
    assert wait_until(lambda: app.logs().count("Application started") == 2, seconds=30)
    assert app.restart_count() == 0 and "new-install" not in app.logs()

    app.restart()
    assert browser.get("/people/").url.path == "/people/"  # the same secret key, so still logged in

    browser.submit("/logout/")
    assert browser.get("/").url.path == "/login/"
    assert browser.submit("/login/", username="admin", password="wrong").url.path == "/login/"
    assert browser.submit("/login/", username="admin", password=PASSWORD).url.path == "/"


def test_setup_and_passwords_are_off_with_a_login_server(app: App):
    browser = Browser()
    assert browser.get("/setup/").url.port == 18002  # the login server
    assert "Setup code" not in app.logs() and "/setup/" not in app.logs()
