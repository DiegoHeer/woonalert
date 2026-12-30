import subprocess
import time
from collections.abc import Callable
from pathlib import Path

import pytest

COMPOSE = ["docker", "compose", "-f", str(Path(__file__).parent / "compose.yaml")]


class App:
    def manage(self, *args: str) -> str:
        return self._compose("exec", "-T", "app", "python", "manage.py", *args)

    def shell(self, code: str) -> str:
        return self.manage("shell", "--no-imports", "-c", code).strip()

    def restart(self) -> None:
        self._compose("restart", "app")
        self.wait_healthy()

    def kill_process(self, name: str) -> None:
        code = (
            "import os, pathlib, signal\n"
            "for p in pathlib.Path('/proc').glob('[0-9]*/cmdline'):\n"
            f"    if {name!r} in p.read_bytes().decode().split(chr(0)): os.kill(int(p.parent.name), signal.SIGKILL)"
        )
        self._compose("exec", "-T", "app", "python", "-c", code)

    def restart_count(self) -> int:
        return int(self._inspect("{{.RestartCount}}"))

    def wait_healthy(self, seconds: int = 60) -> bool:
        return wait_until(lambda: self._inspect("{{.State.Health.Status}}") == "healthy", seconds)

    def _inspect(self, template: str) -> str:
        container = self._compose("ps", "-aq", "app").strip()
        return _run("docker", "inspect", "-f", template, container).strip()

    def _compose(self, *args: str) -> str:
        return _run(*COMPOSE, *args)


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
