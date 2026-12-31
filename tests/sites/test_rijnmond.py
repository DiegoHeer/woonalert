import json
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import httpx
import pytest

from sites.base import Allocation, SiteError
from sites.rijnmond import Rijnmond
from tests.conftest import by_address, load

READER = Rijnmond()
AMSTERDAM = ZoneInfo("Europe/Amsterdam")


@pytest.fixture
def homes(client_for):
    return by_address(READER.fetch(client_for(load("rijnmond.json"))).homes)


def test_maps_a_home(homes):
    home = homes["Ganzenhoek 30"]
    assert (home.rent, home.bedrooms, home.place) == (Decimal("937.23"), 3, "Spijkenisse")
    assert home.municipality == "Nissewaard"
    assert home.allocation is Allocation.WAITING_TIME
    assert home.published_at == datetime.fromisoformat("2026-12-30T20:00:00+01:00")
    assert home.url.startswith("https://www.woonnetrijnmond.nl/nl-NL/aanbod/advertentie/Spijkenisse-Ganzenhoek-30-")


def test_address_without_house_number_has_no_loose_space(client_for):
    page = load("rijnmond.json")
    row = page["data"]["housingPublications"]["nodes"]["edges"][0]["node"]
    row["unit"]["location"]["addressLine1"] = "Kapteynhof "
    assert "Kapteynhof" in by_address(READER.fetch(client_for(page)).homes)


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

    found = READER.fetch(httpx.Client(transport=httpx.MockTransport(respond)))
    assert len(found.homes) == len(page["edges"]) - 1


def test_one_bad_row_is_skipped_and_counted(client_for):
    found = READER.fetch(client_for(load("rijnmond.json")))
    assert (len(found.homes), found.skipped) == (9, 1)


def test_home_without_a_group_is_for_everyone(client_for):
    payload = load("rijnmond.json")
    row = payload["data"]["housingPublications"]["nodes"]["edges"][0]
    row["node"]["unit"]["suitability"] = None
    payload["data"]["housingPublications"]["nodes"]["edges"] = [row]
    assert READER.fetch(client_for(payload)).homes[0].other_groups == ()


def test_endless_pages_is_an_error(client_for):
    payload = load("rijnmond.json")
    payload["data"]["housingPublications"]["nodes"]["pageInfo"] = {"hasNextPage": True, "endCursor": "again"}
    with pytest.raises(SiteError, match="pages"):
        READER.fetch(client_for(payload))


def test_condition_without_text_stays_visible(client_for, homes):
    rules = {"name": None, "or": [{"name": "Starters"}, {"name": None}]}
    publication = {"requirementMatchRules": rules, "priorityMatchRules": {"name": None}}
    payload = {"data": {"housingPublicationMatchRules": {"publication": publication}}}
    home = READER.with_rules(client_for(payload), homes["Ganzenhoek 30"])
    assert home.requirements == {"or": [{"name": "Starters"}, {"name": "Onbekende voorwaarde"}]}
    assert home.priorities is None


def test_missing_rules_are_a_site_error(client_for, homes):
    with pytest.raises(SiteError):
        READER.with_rules(
            client_for({"data": {"housingPublicationMatchRules": {"publication": None}}}), homes["Ganzenhoek 30"]
        )


def test_mostly_bad_rows_is_an_error(client_for):
    payload = load("rijnmond.json")
    payload["data"]["housingPublications"]["nodes"]["edges"] = [{"node": {"id": "a"}}, {"node": {"id": "b"}}]
    with pytest.raises(SiteError):
        READER.fetch(client_for(payload))


NO_HOMES = {"pageInfo": {"hasNextPage": False}, "edges": []}


@pytest.mark.parametrize(
    ("payload", "status"),
    [
        ({}, 500),
        ({"errors": [{"message": "nope"}]}, 200),
        ({}, 200),
        ([], 200),
        ({"data": {"housingPublications": {"nodes": None}}}, 200),
        ({"data": {"housingPublications": {"nodes": NO_HOMES}}}, 200),
    ],
)
def test_failures_are_site_errors(client_for, payload, status):
    with pytest.raises(SiteError):
        READER.fetch(client_for(payload, status))


def test_first_picture(homes):
    assert homes["Ganzenhoek 30"].photo_url == "https://filecabinet.embracecloud.nl/ganzenhoek.jpg"
    assert homes["Rijnsingel 437"].photo_url is None


def test_problem_with_one_picture_does_not_fail_the_check(client_for):
    answer = load("rijnmond.json")
    path = ["housingPublications", "nodes", "edges", 0, "node", "unit", "photos"]
    answer["errors"] = [{"message": "no photo", "path": path}]
    assert READER.fetch(client_for(answer)).homes
    answer["errors"].append({"message": "broken", "path": ["housingPublications"]})
    with pytest.raises(SiteError, match="broken"):
        READER.fetch(client_for(answer))


def test_directkans_closes_at_quarter_past_eight(homes):
    home = homes["Voorbeeldstraat 1"]
    closes = home.closes_at.astimezone(AMSTERDAM)
    assert (closes.date(), closes.hour, closes.minute) == (home.published_at.astimezone(AMSTERDAM).date(), 20, 15)
    assert homes["Rijnsingel 437"].closes_at is None


def test_position(homes):
    home = homes["Mathenesserdijk 9"]
    assert (home.latitude, home.longitude) == (51.91374023, 4.43329391)
    assert isinstance(home.latitude, float)


def test_home_without_a_position(homes):
    assert (homes["Rijnsingel 437"].latitude, homes["Rijnsingel 437"].longitude) == (None, None)


def test_problem_with_one_position_does_not_fail_the_check(client_for):
    answer = load("rijnmond.json")
    path = ["housingPublications", "nodes", "edges", 0, "node", "unit", "location", "geoPosition"]
    answer["errors"] = [{"message": "no position", "path": path}]
    assert READER.fetch(client_for(answer)).homes


def test_asks_the_site_for_the_position():
    asked = []

    def respond(request: httpx.Request) -> httpx.Response:
        asked.append(json.loads(request.content)["query"])
        return httpx.Response(200, json=load("rijnmond.json"))

    READER.fetch(httpx.Client(transport=httpx.MockTransport(respond)))
    assert "geoPosition { latitude longitude }" in asked[0]
