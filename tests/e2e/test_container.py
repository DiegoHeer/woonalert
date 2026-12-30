import pytest

from tests.e2e.conftest import App, wait_until

pytestmark = pytest.mark.e2e


def test_container_becomes_healthy(app: App):
    assert app.wait_healthy()


def test_container_restarts_when_the_bot_dies(app: App):
    before = app.restart_count()
    app.kill_process("runbot")
    assert wait_until(lambda: app.restart_count() > before, seconds=60)
    assert app.wait_healthy()


def test_data_survives_a_restart(app: App):
    app.shell("from django.contrib.auth.models import User; User.objects.get_or_create(username='kept')")
    app.restart()
    assert app.shell("from django.contrib.auth.models import User; print(User.objects.count())") == "1"
