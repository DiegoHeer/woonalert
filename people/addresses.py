"""Finds Dutch addresses with PDOK, the free map service of the Dutch government."""

import re
from dataclasses import dataclass

import httpx
from loguru import logger

from config.env import env

LONGEST = 200
KINDS = "type:(adres OR postcode OR weg)"
FIELDS = "id,weergavenaam,centroide_ll"
POINT = re.compile(r"POINT\((?P<longitude>[\d.]+) (?P<latitude>[\d.]+)\)")


class AddressError(Exception):
    """The address service gave no answer that can be used."""


@dataclass(frozen=True)
class Address:
    id: str
    name: str
    latitude: float
    longitude: float


def search(text: str) -> list[Address]:
    if len(text) > LONGEST:
        return []
    return _ask("free", q=text, fq=KINDS, rows="3")


def find(id: str) -> Address | None:
    return next(iter(_ask("lookup", id=id)), None)


def _ask(method: str, **parameters: str) -> list[Address]:
    try:
        with _client() as client:
            answer = client.get(f"{env.address_url}/{method}", params=parameters | {"fl": FIELDS})
        return [_read(row) for row in answer.raise_for_status().json()["response"]["docs"]]
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
        problem = type(error).__name__  # the text of the error can hold the typed address
        logger.warning("The address search failed: {}", problem)
        raise AddressError(problem) from None


def _read(row: dict[str, str]) -> Address:
    if not (point := POINT.fullmatch(row["centroide_ll"])):
        raise ValueError("No point")
    return Address(row["id"], row["weergavenaam"], float(point["latitude"]), float(point["longitude"]))


def _client() -> httpx.Client:
    return httpx.Client(timeout=5)
