from html import unescape

import pytest
from django.contrib.auth.models import User

from config.env import env


@pytest.fixture
def panel(client, db, monkeypatch):
    monkeypatch.setattr(env, "telegram_bot_token", "1:test")
    client.force_login(User.objects.create_user("admin", is_staff=True, is_superuser=True))
    return client


def text_of(answer) -> str:
    return unescape(answer.content.decode())
