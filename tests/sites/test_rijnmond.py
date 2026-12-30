import json
from datetime import datetime
from decimal import Decimal

import httpx
import pytest

from sites.base import Allocation, SiteError
from sites.rijnmond import Rijnmond
from tests.conftest import by_address, load

READER = Rijnmond()


@pytest.fixture
def homes(client_for):
    return by_address(READER.fetch(client_for(load("rijnmond.json"))))


def test_maps_a_home(homes):
    home = homes["Ganzenhoek 30"]
    assert (home.rent, home.bedrooms, home.place) == (Decimal("937.23"), 3, "Spijkenisse")
    assert home.municipality == "Nissewaard"
    assert home.allocation is Allocation.WAITING_TIME
    assert home.published_at == datetime.fromisoformat("2026-12-30T20:00:00+01:00")
    assert home.url.startswith("https://www.woonnetrijnmond.nl/nl-NL/aanbod/advertentie/Spijkenisse-Ganzenhoek-30-")


def test_rent_zero_is_unknown(homes):
    assert homes["Willem de Zwijgerlaan 14"].rent is None


def test_part_of_town_belongs_to_its_municipality(homes):
    assert homes["Viskaarweg 132"].municipality == "Rotterdam"


def test_unknown_place_has_no_municipality(homes):
    assert homes["Voorbeeldstraat 1"].municipality is None


def test_allocation_types(homes):
    assert homes["Viskaarweg 132"].allocation is Allocation.OUTSIDE_LANDLORD
    assert homes["Rijnsingel 437"].allocation is Allocation.LOTTERY
    assert homes["Willem de Zwijgerlaan 14"].allocation is Allocation.WISH_AND_WAIT
    assert homes["Voorbeeldstraat 1"].allocation is Allocation.DIRECT_KANS


def test_age_groups(homes):
    senior, young = homes["Nancy Zeelenbergsingel 541W"], homes["Johan de Wittstraat 13"]
    assert (senior.min_age, senior.max_age) == (55, None)
    assert (young.min_age, young.max_age) == (21, 27)
    assert homes["Ganzenhoek 30"].min_age is None


def test_other_groups(homes):
    assert [home.address for home in homes.values() if home.large_family]
    assert ("starters",) in {home.other_groups for home in homes.values()}


def test_rules_keep_the_tree_without_html_spaces(client_for, homes):
    home = READER.with_rules(client_for(load("rijnmond_rules.json")["Viskaarweg 132"]), homes["Viskaarweg 132"])
    options = home.requirements["and"][0]["or"]
    assert options[0] == {"name": "een huishouden van 1 persoon en inkomen vanaf € 53.306,- per jaar"}
    assert len(options) == 4
    assert home.priorities is not None


def test_follows_pages():
    first, second = load("rijnmond.json"), load("rijnmond.json")
    page = first["data"]["housingPublications"]["nodes"]
    page["pageInfo"] = {"hasNextPage": True, "endCursor": "next"}
    second["data"]["housingPublications"]["nodes"]["edges"] = []

    def respond(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=second if json.loads(request.content)["variables"]["after"] else first)

    homes = READER.fetch(httpx.Client(transport=httpx.MockTransport(respond)))
    assert len(homes) == len(page["edges"]) - 1


def test_one_bad_row_is_skipped(homes):
    assert len(homes) == len(load("rijnmond.json")["data"]["housingPublications"]["nodes"]["edges"]) - 1


def test_mostly_bad_rows_is_an_error(client_for):
    payload = load("rijnmond.json")
    payload["data"]["housingPublications"]["nodes"]["edges"] = [{"node": {"id": "a"}}, {"node": {"id": "b"}}]
    with pytest.raises(SiteError):
        READER.fetch(client_for(payload))


@pytest.mark.parametrize(("payload", "status"), [({}, 500), ({"errors": [{"message": "nope"}]}, 200), ({}, 200)])
def test_failures_are_site_errors(client_for, payload, status):
    with pytest.raises(SiteError):
        READER.fetch(client_for(payload, status))
