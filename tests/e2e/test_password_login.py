import re

import pytest

from tests.e2e.conftest import App, Browser

pytestmark = pytest.mark.e2e

PASSWORD = "long enough 1"


def test_first_admin_sets_a_password_with_the_code_from_the_logs():
    app, browser = App("password-app"), Browser("http://panel.test:18003")
    assert app.wait_healthy()
    code = re.search(r"Setup code: (\w+)", app.logs())[1]
    new_password = {"password1": PASSWORD, "password2": PASSWORD}

    assert browser.get("/").url.path == "/setup/"
    assert browser.submit("/setup/", username="admin", code="wrong", **new_password).url.path == "/setup/"
    assert browser.submit("/setup/", username="admin", code=code, **new_password).url.path == "/"

    browser.submit("/logout/")
    assert browser.get("/").url.path == "/login/"
    assert browser.submit("/login/", username="admin", password="wrong").url.path == "/login/"
    assert browser.submit("/login/", username="admin", password=PASSWORD).url.path == "/"


def test_setup_and_passwords_are_off_with_a_login_server(app: App):
    browser = Browser()
    assert browser.get("/setup/").url.port == 18002  # the login server
    assert "Setup code" not in app.logs() and "/setup/" not in app.logs()
