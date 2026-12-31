from abc import ABC, abstractmethod
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any, TypedDict
from urllib.parse import quote, urljoin

import httpx
from loguru import logger


class SiteError(Exception):
    """The site could not be read, so its homes are unknown."""


NETHERLANDS = ((50.7, 53.6), (3.3, 7.3))
UNREADABLE = (KeyError, IndexError, TypeError, ValueError, AttributeError, ArithmeticError)


class Allocation(StrEnum):
    WAITING_TIME = "waiting_time"
    LOTTERY = "lottery"
    DIRECT_KANS = "direct_kans"
    WISH_AND_WAIT = "wish_and_wait"
    OUTSIDE_LANDLORD = "outside_landlord"
    FIRST_TO_RESPOND = "first_to_respond"
    NEW_BUILD_PROJECT = "new_build_project"
    OTHER = "other"


# A tree with conditions at the ends. Limits include their own value.
Rule = TypedDict(
    "Rule",
    {
        "and": list["Rule"],
        "or": list["Rule"],
        "name": str,
        "min_people": int,
        "max_people": int,
        "min_children": int,
        "max_children": int,
        "min_income": int,
        "max_income": int,
        "exception": bool,  # only counts in special cases that the site does not explain
    },
    total=False,
)


@dataclass(frozen=True)
class HomeData:
    site: str
    external_id: str
    url: str
    address: str
    place: str
    municipality: str | None
    rent: Decimal | None
    bedrooms: int | None
    allocation: Allocation
    min_age: int | None = None
    max_age: int | None = None
    large_family: bool = False
    other_groups: tuple[str, ...] = ()
    requirements: Rule | None = None
    priorities: Rule | None = None
    published_at: datetime | None = None
    closes_at: datetime | None = None
    photo_url: str | None = None
    latitude: float | None = None
    longitude: float | None = None


@dataclass(frozen=True)
class Found:
    homes: list[HomeData]
    skipped: int


class SiteReader(ABC):
    code: str
    name: str
    municipalities: tuple[str, ...]
    rules_per_home = False

    @abstractmethod
    def fetch(self, client: httpx.Client) -> Found:
        """Return every home that is online now. Raise SiteError when that is not possible."""

    def with_rules(self, client: httpx.Client, home: HomeData) -> HomeData:
        """Add the conditions of one home. Only used when `rules_per_home` is set."""
        return home


def request_json(client: httpx.Client, method: str, url: str, **options: Any) -> Any:
    try:
        return client.request(method, url, **options).raise_for_status().json(parse_float=Decimal)
    except (httpx.HTTPError, ValueError) as error:
        raise SiteError(f"{type(error).__name__}: {error}") from error


@contextmanager
def reading_answer() -> Iterator[None]:
    try:
        yield
    except UNREADABLE as error:
        raise SiteError(f"Unexpected answer: {error!r}") from error


def parse_rows(site: str, rows: Iterable[dict], parse: Callable[[dict], HomeData]) -> Found:
    homes, skipped = [], 0
    for row in rows:
        try:
            homes.append(parse(row))
        except UNREADABLE as error:
            skipped += 1
            logger.warning("{}: skipped unreadable home: {!r}", site, error)
    if skipped > len(homes):
        raise SiteError(f"{skipped} of {skipped + len(homes)} homes are unreadable")
    return Found(homes, skipped)


def if_readable[T](read: Callable[[], T]) -> T | None:
    """For details that are nice to have: a strange value must not lose the home."""
    try:
        return read()
    except UNREADABLE:
        return None


def position(read: Callable[[], tuple[Any, Any]]) -> dict[str, float | None]:
    """Both numbers, or none of them when the site gives no place in the Netherlands."""
    point = if_readable(lambda: tuple(float(number) for number in read()))
    if point and all(low <= number <= high for number, (low, high) in zip(point, NETHERLANDS, strict=True)):
        return {"latitude": point[0], "longitude": point[1]}
    return {"latitude": None, "longitude": None}


def photo_address(site_url: str, path: str) -> str:
    return urljoin(site_url, quote(path, safe="/:?=&%"))


def rent_or_unknown(value: Decimal | int | None) -> Decimal | None:
    return Decimal(value) if value else None


def new_client() -> httpx.Client:
    return httpx.Client(timeout=30, headers={"User-Agent": "woonalert (personal rental alerts)"})
