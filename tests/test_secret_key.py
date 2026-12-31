import stat

from config.secret_key import own_secret_key
from tests.test_health import run_manage


def test_the_key_is_made_once_and_kept(tmp_path):
    key = own_secret_key(tmp_path)
    assert len(key) >= 50 and own_secret_key(tmp_path) == key
    assert stat.S_IMODE((tmp_path / "secret_key").stat().st_mode) == 0o600
    assert [file.name for file in tmp_path.iterdir()] == ["secret_key"]


def test_each_install_has_another_key(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    assert own_secret_key(tmp_path / "a") != own_secret_key(tmp_path / "b")


def test_production_starts_without_a_key_in_the_settings(tmp_path):
    database = str(tmp_path / "app.sqlite3")
    code = "from django.conf import settings; print(settings.SECRET_KEY)"
    first, second = (
        run_manage("shell", "--no-imports", "-c", code, DEBUG="false", DJANGO_SECRET_KEY="", DATABASE_PATH=database)
        for _ in range(2)
    )
    assert first.stdout == second.stdout == (tmp_path / "secret_key").read_text() + "\n"


def test_a_key_in_the_settings_wins(tmp_path):
    code = "from django.conf import settings; print(settings.SECRET_KEY)"
    database = str(tmp_path / "app.sqlite3")
    result = run_manage(
        "shell", "--no-imports", "-c", code, DEBUG="false", DJANGO_SECRET_KEY="mine", DATABASE_PATH=database
    )
    assert result.stdout == "mine\n" and not (tmp_path / "secret_key").exists()
