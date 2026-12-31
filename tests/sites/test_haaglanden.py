from datetime import datetime
from decimal import Decimal

import httpx
import pytest

from sites.base import Allocation, HomeData, SiteError
from sites.haaglanden import Haaglanden
from tests.conftest import by_address, load

READER = Haaglanden()


@pytest.fixture
def homes(client_for):
    return by_address(READER.fetch(client_for(load("haaglanden.json"))).homes)


def change_first_home(client_for, **changes) -> HomeData:
    payload = load("haaglanden.json")
    payload["data"] = [next(row for row in payload["data"] if row["id"] == 268301) | changes]
    return READER.fetch(client_for(payload)).homes[0]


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


def test_every_other_priority_is_kept_once(homes):
    assert homes["Sint Martinuslaan 280"].priorities == {"and": [{"name": "65-plussers"}, {"name": "Doorstromers"}]}


def test_every_kind_of_moving_on_priority_has_one_name(client_for):
    codes = [{"code": "doorstroming"}, {"code": "DoorstromingHuishoudensDieGroteWoningAchterlatenInGemeente"}]
    home = change_first_home(client_for, sorteringBeleidsregels=codes)
    assert home.priorities == {"and": [{"name": "Doorstromers"}]}


def test_unknown_priority_is_kept_as_its_code(client_for):
    home = change_first_home(client_for, sorteringBeleidsregels=[{"code": "newRule"}])
    assert home.priorities == {"and": [{"name": "newRule"}]}


def test_unknown_rent_keeps_the_home_without_income_rules(client_for):
    home = change_first_home(client_for, netRent=None)
    assert home.rent is None
    assert home.requirements == {"and": [{"min_people": 4, "max_people": 5}]}


def test_senior_group_without_an_age_still_has_its_age_limit(client_for):
    assert change_first_home(client_for, doelgroepen=[{"code": "65_plus"}], minimumAge=18).min_age == 65


@pytest.mark.parametrize(
    "special",
    [{"corporatieId": 4}, {"plaatsId": 2}, {"leeftijd": {"min": 0, "max": 27}}, {"aowLeeftijdAlsLeeftijdMin": 1}],
)
def test_income_rule_for_special_cases_is_an_exception(client_for, special):
    rule = {
        "corporatieId": None,
        "plaatsId": None,
        "leeftijd": {"min": 0, "max": 999},
        "aowLeeftijdAlsLeeftijdMin": 0,
        "aowLeeftijdAlsLeeftijdMax": 0,
        "huishoudGrootte": {"min": 1, "max": 1},
        "huurprijs": {"min": "0.00", "max": "999.00"},
        "inkomen": {"min": "0.00", "max": "30000.00"},
        "inkomenUitzondering": {"min": "0.00", "max": "30000.00"},
    }
    home = change_first_home(client_for, relatieHuurInkomenRegels=[rule | special])
    assert [option.get("exception") for option in home.requirements["and"][-1]["or"]] == [True]


def test_reads_every_page():
    pages = [load("haaglanden.json") | {"_metadata": {"page_count": 2}} for _ in range(2)]

    def respond(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=pages[int(request.url.params["page"])])

    found = READER.fetch(httpx.Client(transport=httpx.MockTransport(respond)))
    assert len(found.homes) == 14


def test_too_many_pages_is_an_error(client_for):
    with pytest.raises(SiteError, match="pages"):
        READER.fetch(client_for(load("haaglanden.json") | {"_metadata": {"page_count": 99}}))


def test_new_build_project(homes):
    project = homes["Tuindershof Fase 3B: Orchideetuin"]
    assert project.allocation is Allocation.NEW_BUILD_PROJECT
    assert (project.municipality, project.place, project.bedrooms) == ("Pijnacker-Nootdorp", "Pijnacker", 2)
    assert project.rent is None
    assert project.closes_at == datetime.fromisoformat("2026-12-31T19:00:00+00:00")
    assert project.external_id == "project-7"
    assert project.url.endswith("/nieuwbouwprojecten/verzameladvertenties/details/7p-tuindershoffase3borchideetuin")


def test_place_has_no_province_suffix(homes):
    assert "Rijswijk" in {home.place for home in homes.values()}


def test_one_bad_row_is_skipped_and_counted(client_for):
    found = READER.fetch(client_for(load("haaglanden.json")))
    assert (len(found.homes), found.skipped) == (7, 1)


def test_mostly_bad_rows_is_an_error(client_for):
    with pytest.raises(SiteError):
        READER.fetch(client_for({"_metadata": {"page_count": 1}, "data": [{"id": 1}, {"id": 2}]}))


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(500),
        httpx.Response(200, text="<html>"),
        httpx.Response(200),
        httpx.Response(200, json=[]),
        httpx.Response(200, json={"data": [{}]}),
        httpx.Response(200, json={"_metadata": {"page_count": 1}, "data": []}),
    ],
)
def test_failures_are_site_errors(response):
    with pytest.raises(SiteError):
        READER.fetch(httpx.Client(transport=httpx.MockTransport(lambda _: response)))


def test_timeout_is_a_site_error():
    def time_out(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(SiteError):
        READER.fetch(httpx.Client(transport=httpx.MockTransport(time_out)))


def test_no_maximum_income_is_no_limit(client_for):
    row = next(row for row in load("haaglanden.json")["data"] if row.get("street") == "Sint Martinuslaan")
    rules = [rule | {"inkomen": {"min": "45479", "max": "9999999"}} for rule in row["relatieHuurInkomenRegels"]]
    incomes = change_first_home(client_for, relatieHuurInkomenRegels=rules).requirements["and"][-1]["or"]
    assert {"min_people": 1, "max_people": 1, "min_income": 45479} in incomes


def test_first_picture(homes):
    folder = "https://www.woonnet-haaglanden.nl/portal/uploads/"
    assert homes["Sint Martinuslaan 280"].photo_url == folder + "dwelling/pictures/first.JPG"
    assert homes["Tuindershof Fase 3B: Orchideetuin"].photo_url == folder + "project/afbeelding/project.jpg"
    assert homes["Fuut 2"].photo_url is None


@pytest.mark.parametrize("pictures", [None, [{}], "broken"])
def test_strange_pictures_do_not_lose_the_home(client_for, pictures):
    assert change_first_home(client_for, pictures=pictures).photo_url is None


def test_picture_address_is_made_safe(client_for):
    home = change_first_home(client_for, pictures=[{"uri": "/portal/uploads/first floor.jpg"}])
    assert home.photo_url == "https://www.woonnet-haaglanden.nl/portal/uploads/first%20floor.jpg"
    home = change_first_home(client_for, pictures=[{"uri": "https://example.com/a%20b.jpg"}])
    assert home.photo_url == "https://example.com/a%20b.jpg"


def test_position(homes):
    home = homes["Sint Martinuslaan 280"]
    assert (home.latitude, home.longitude) == (52.0730, 4.4040)
    assert isinstance(home.latitude, float)


@pytest.mark.parametrize("values", [(None, 4.4), (52.0, None), (0, 0), ("x", 4.4), (4.4, 52.0)])
def test_strange_position_is_unknown(client_for, values):
    home = change_first_home(client_for, latitude=values[0], longitude=values[1])
    assert (home.latitude, home.longitude) == (None, None)
