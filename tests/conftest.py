import json
from collections.abc import Callable
from pathlib import Path

import httpx
import pytest

from sites.base import HomeData
from tests.bot.conftest import add_home, telegram  # noqa: F401

FIXTURES = Path(__file__).parent / "fixtures"


def load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text())


@pytest.fixture
def client_for() -> Callable[..., httpx.Client]:
    def make(payload: object, status: int = 200) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(status, json=payload)))

    return make


def by_address(homes: list[HomeData]) -> dict[str, HomeData]:
    return {home.address: home for home in homes}
