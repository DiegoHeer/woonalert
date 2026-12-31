import json
import subprocess
import time
from collections.abc import Callable
from itertools import count
from pathlib import Path
from urllib.request import Request, urlopen

import httpx
import pytest

COMPOSE = ["docker", "compose", "-f", str(Path(__file__).parent / "compose.yaml")]


class App:
    def __init__(self, service: str = "app") -> None:
        self.service = service

    def manage(self, *args: str) -> str:
        return self._compose("exec", "-T", self.service, "python", "manage.py", *args)

    def shell(self, code: str) -> str:
        return self.manage("shell", "--no-imports", "-c", code).strip()

    def logs(self) -> str:
        return self._compose("logs", "--no-color", self.service)

    def restart(self) -> None:
        self._compose("restart", self.service)
        self.wait_healthy()

    def kill_process(self, name: str) -> None:
        code = (
            "import os, pathlib, signal\n"
            "for p in pathlib.Path('/proc').glob('[0-9]*/cmdline'):\n"
            f"    if {name!r} in p.read_bytes().decode().split(chr(0)): os.kill(int(p.parent.name), signal.SIGKILL)"
        )
        self._compose("exec", "-T", self.service, "python", "-c", code)

    def restart_count(self) -> int:
        return int(self._inspect("{{.RestartCount}}"))

    def wait_healthy(self, seconds: int = 60) -> bool:
        return wait_until(lambda: self._inspect("{{.State.Health.Status}}") == "healthy", seconds)

    def _inspect(self, template: str) -> str:
        container = self._compose("ps", "-aq", self.service).strip()
        return _run("docker", "inspect", "-f", template, container).strip()

    def _compose(self, *args: str) -> str:
        return _run(*COMPOSE, *args)


class Chat:
    """A chat with the bot, through the fake Telegram server."""

    server = "http://127.0.0.1:18001/test/"
    numbers = count(int(time.time()))

    def __init__(self, chat_id: int) -> None:
        self.chat_id = chat_id

    def say(self, text: str) -> str:
        entities = [{"type": "bot_command", "offset": 0, "length": len(text.split()[0])}] if text[0] == "/" else []
        return self._act({"message": self._message(text) | {"entities": entities}})

    def tap(self, data: str) -> str:
        callback = {"id": "1", "from": self._user(), "chat_instance": "1", "data": data}
        return self._act({"callback_query": callback | {"message": self._message("old")}})

    def received(self) -> list[str]:
        calls = json.load(urlopen(self.server + "calls"))
        return [call["text"] for call in calls if call.get("chat_id") == str(self.chat_id) and "text" in call]

    def _act(self, content: dict) -> str:
        before = len(self.received())
        update = json.dumps({"update_id": next(self.numbers)} | content).encode()
        urlopen(Request(self.server + "update", data=update))
        assert wait_until(lambda: len(self.received()) > before, seconds=15)
        return self.received()[-1]

    def _user(self) -> dict:
        return {"id": self.chat_id, "is_bot": False, "first_name": "Test"}

    def _message(self, text: str) -> dict:
        chat = {"id": self.chat_id, "type": "private"}
        return {"message_id": 1, "date": 1_800_000_000, "chat": chat, "from": self._user(), "text": text}


class Browser(httpx.Client):
    """A web browser that can also open the login server inside the Docker network."""

    def __init__(self, base_url: str = "http://localhost:18000") -> None:
        super().__init__(base_url=base_url, follow_redirects=True, transport=_DockerNetwork())

    def sign_in(self, email: str) -> httpx.Response:
        login_page = self.get("/")
        claims = json.dumps({"email": email, "email_verified": True})
        return self.post(login_page.url, data={"username": email, "claims": claims})

    def submit(self, page: str, **changes: str | list[str]) -> httpx.Response:
        """Fill in the form of a person and save it."""
        token = {"csrfmiddlewaretoken": self.cookies["csrftoken"]}
        return self.post(page, data=changes | token)


class _DockerNetwork(httpx.HTTPTransport):
    def handle_request(self, request: httpx.Request) -> httpx.Response:
        if request.url.host == "login":
            request.url = request.url.copy_with(host="127.0.0.1", port=18002)
        if request.url.host == "panel.test":
            request = _to_this_computer(request)
        return super().handle_request(request)


def _to_this_computer(request: httpx.Request) -> httpx.Request:
    """A copy: the cookies must stay with the name in the original request."""
    address = request.url.copy_with(host="127.0.0.1")
    return httpx.Request(
        request.method, address, headers=request.headers, stream=request.stream, extensions=request.extensions
    )


def _run(*command: str) -> str:
    result = subprocess.run(command, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    return result.stdout


def wait_until(condition: Callable[[], bool], seconds: int) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.5)
    return False


@pytest.fixture
def app() -> App:
    running = App()
    assert running.wait_healthy()
    return running
