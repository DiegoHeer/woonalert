import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent


@pytest.fixture
def heartbeat_age(settings, tmp_path):
    settings.DATA_DIR = tmp_path

    def set_age(minutes: int) -> None:
        heartbeat = tmp_path / "bot.heartbeat"
        heartbeat.touch()
        moment = time.time() - minutes * 60
        os.utime(heartbeat, (moment, moment))

    return set_age


def run_manage(*args: str, **environment: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "manage.py", *args], cwd=ROOT, env=os.environ | environment, capture_output=True, text=True
    )


def test_health_is_ok_with_fresh_heartbeat(client, heartbeat_age):
    heartbeat_age(minutes=1)
    assert client.get("/healthz").status_code == 200


def test_health_fails_with_old_heartbeat(client, heartbeat_age):
    heartbeat_age(minutes=6)
    response = client.get("/healthz")
    assert response.status_code == 503
    assert response.json() == {"web": True, "bot": False}


def test_health_fails_when_the_bot_never_started(client, settings, tmp_path):
    settings.DATA_DIR = tmp_path
    assert client.get("/healthz").status_code == 503


def test_beat_makes_the_bot_healthy(client, settings, tmp_path):
    from config.health import beat

    settings.DATA_DIR = tmp_path
    beat()
    assert client.get("/healthz").json() == {"web": True, "bot": True}


def test_production_refuses_default_secret_key():
    result = run_manage("check", DEBUG="false", DJANGO_SECRET_KEY="")
    assert result.returncode != 0
    assert "DJANGO_SECRET_KEY" in result.stderr


def test_log_level_applies_to_our_own_log_lines():
    code = "from loguru import logger; logger.warning('quiet'); logger.error('loud')"
    result = run_manage("shell", "--no-imports", "-c", code, LOG_LEVEL="ERROR")
    assert "loud" in result.stderr
    assert "quiet" not in result.stderr
