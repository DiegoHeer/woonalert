from datetime import datetime
from decimal import Decimal

import httpx
import pytest

from sites.base import Allocation, SiteError
from sites.haaglanden import Haaglanden
from tests.conftest import by_address, load

READER = Haaglanden()


@pytest.fixture
def homes(client_for):
    return by_address(READER.fetch(client_for(load("haaglanden.json"))))


def test_maps_a_home(homes):
    home = homes["Sint Martinuslaan 280"]
    assert (home.rent, home.bedrooms, home.place) == (Decimal("959.71"), 3, "Voorburg")
    assert home.municipality == "Leidschendam-Voorburg"
    assert home.allocation is Allocation.WAITING_TIME
    assert home.closes_at == datetime.fromisoformat("2026-12-31T20:00:00+01:00")


def test_drops_home_swaps(homes):
    assert "Voorbeeldlaan 1" not in homes


def test_link(homes):
    assert homes["Sint Martinuslaan 280"].url == (
        "https://www.woonnet-haaglanden.nl/aanbod/nu-te-huur/te-huur/details/268301-sintmartinuslaan-280-voorburg"
    )


def test_senior_home(homes):
    assert homes["Managuahof 58"].min_age == 55


def test_studio_for_young_students(homes):
    home = homes["Rijswijkseplein 550"]
    assert (home.min_age, home.max_age, home.bedrooms) == (21, 27, 0)
    assert home.other_groups == ("students",)


def test_adult_age_is_no_condition(homes):
    assert homes["Sint Martinuslaan 280"].min_age is None


def test_only_student_homes_are_for_students(homes):
    assert [home.address for home in homes.values() if home.other_groups] == ["Rijswijkseplein 550"]


def test_household_and_income_rules_for_this_rent(homes):
    people, incomes = homes["Sint Martinuslaan 280"].requirements["and"]
    assert people == {"min_people": 4, "max_people": 5}
    assert {"min_people": 1, "max_people": 1, "min_income": 30250, "max_income": 53305} in incomes["or"]
    assert all(rule["max_income"] <= 58863 for rule in incomes["or"])


def test_children_rule(homes):
    assert {"min_children": 1, "max_children": 3} in homes["Fuut 2"].requirements["and"]


def test_wider_income_limit_is_marked_as_an_exception(homes):
    incomes = homes["B.H. Heldtlaan 141"].requirements["and"][-1]["or"]
    assert {"min_people": 1, "max_people": 1, "min_income": 0, "max_income": 30250} in incomes
    assert {"min_people": 1, "max_people": 1, "min_income": 0, "max_income": 53305, "exception": True} in incomes


def test_local_priority(homes):
    assert {"name": "Inwoners uit de gemeente Westland"} in homes["Fuut 2"].priorities["and"]
    assert homes["Sint Martinuslaan 280"].priorities is None


def test_new_build_project(homes):
    project = homes["Tuindershof Fase 3B: Orchideetuin"]
    assert project.allocation is Allocation.NEW_BUILD_PROJECT
    assert (project.municipality, project.place, project.bedrooms) == ("Pijnacker-Nootdorp", "Pijnacker", 2)
    assert project.rent is None
    assert project.closes_at == datetime.fromisoformat("2026-12-14T00:00:00+00:00")
    assert project.external_id == "project-7"
    assert project.url.endswith("/nieuwbouwprojecten/verzameladvertenties/details/7p-tuindershoffase3borchideetuin")


def test_place_has_no_province_suffix(homes):
    assert "Rijswijk" in {home.place for home in homes.values()}


def test_one_bad_row_is_skipped(homes):
    assert len(homes) == 7


def test_mostly_bad_rows_is_an_error(client_for):
    with pytest.raises(SiteError):
        READER.fetch(client_for({"data": [{"id": 1}, {"id": 2}]}))


@pytest.mark.parametrize("response", [httpx.Response(500), httpx.Response(200, text="<html>"), httpx.Response(200)])
def test_failures_are_site_errors(response):
    with pytest.raises(SiteError):
        READER.fetch(httpx.Client(transport=httpx.MockTransport(lambda _: response)))


def test_timeout_is_a_site_error():
    def time_out(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(SiteError):
        READER.fetch(httpx.Client(transport=httpx.MockTransport(time_out)))
