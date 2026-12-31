from config.env import Env


def test_empty_setting_counts_as_not_set(monkeypatch):
    monkeypatch.setenv("ADMIN_CHAT_ID", "")
    assert Env(_env_file=None).admin_chat_id is None
