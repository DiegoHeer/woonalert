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


class FakeAddresses:
    """Stands in for the address search. `status` and `payload` are its next answers."""

    def __init__(self) -> None:
        self.status, self.payload = 200, addresses_answer(COOLSINGEL)
        self.failure: Exception | None = None
        self.asked: list[httpx.URL] = []

    def client(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self._answer))

    def _answer(self, request: httpx.Request) -> httpx.Response:
        self.asked.append(request.url)
        if self.failure:
            raise self.failure
        return httpx.Response(self.status, json=self.payload)


COOLSINGEL = {
    "id": "adr-2b8ff43ab15e2797010d826e22b3ff80",
    "weergavenaam": "Coolsingel 40, 3011AD Rotterdam",
    "centroide_ll": "POINT(4.47920127 51.92272076)",
}


def addresses_answer(*found: dict) -> dict:
    return {"response": {"numFound": len(found), "docs": list(found)}}


@pytest.fixture
def addresses(monkeypatch) -> FakeAddresses:
    fake = FakeAddresses()
    monkeypatch.setattr("people.addresses._client", fake.client)
    return fake


def by_address(homes: list[HomeData]) -> dict[str, HomeData]:
    return {home.address: home for home in homes}
