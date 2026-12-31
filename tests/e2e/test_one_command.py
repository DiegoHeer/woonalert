"""The one command from the README, with the image of this test in place of the published one."""

import re
import shlex
import subprocess
from pathlib import Path

import pytest

from tests.e2e.conftest import Browser, wait_until

pytestmark = pytest.mark.e2e

README = Path(__file__).parents[2] / "README.md"
NAME = "woonalert-e2e-run"


@pytest.fixture
def started():
    command = re.search(r"^docker run .*$", README.read_text(), re.MULTILINE)[0]
    for published, ours in {
        "--name woonalert ": f"--name {NAME} ",
        "127.0.0.1:8000:": "127.0.0.1:18004:",
        "woonalert-data:": f"{NAME}-data:",
        "ghcr.io/diegoheer/woonalert:latest": "woonalert:e2e",
    }.items():
        assert published in command
        command = command.replace(published, ours)
    try:
        subprocess.run(shlex.split(command), check=True)
        yield
    finally:  # docker leaves a container behind when its port is in use
        subprocess.run(["docker", "rm", "-f", NAME])
        subprocess.run(["docker", "volume", "rm", "-f", f"{NAME}-data"])


def is_healthy() -> bool:
    status = ["docker", "inspect", "-f", "{{.State.Health.Status}}", NAME]
    return subprocess.run(status, capture_output=True, text=True).stdout.strip() == "healthy"


def test_the_command_from_the_readme_opens_the_setup_page(started):
    assert wait_until(is_healthy, seconds=60)
    page = Browser("http://localhost:18004").get("/")
    assert page.url.path == "/setup/" and "Setup code" not in page.text
