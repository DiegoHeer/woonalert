import re
from datetime import timedelta

import pytest
from django.utils import timezone
from django.utils.formats import date_format

from people.models import Person
from tests.bot.conftest import add_match, add_person, add_place
from tests.panel.conftest import text_of

pytestmark = pytest.mark.django_db

TOO_EXPENSIVE = [{"code": "rent", "values": {"rent": "1200.00", "max": "900.00"}}]
WRONG_TOWN = [{"code": "place", "values": {"place": "Ridderkerk"}}]


def shown(panel, **filters) -> list[str]:
    answer = panel.get("/homes/", filters)
    assert answer.status_code == 200
    return [name.split(",")[0] for name in re.findall(r"<h3>(.+?)</h3>", text_of(answer))]


def sentences(page: str) -> list[str]:
    found = re.findall(r'<p class="line">(.+?)</p>|<summary>(.+?)</summary>|<p class="why">(.+?)</p>', page, re.DOTALL)
    return [" ".join(re.sub(r"<[^>]+>", "", "".join(parts)).split()) for parts in found]


@pytest.fixture
def two_people(add_home) -> tuple[Person, Person]:
    """Four homes: one sent to Anna, one hidden for both, one waiting for Bo, one of the other site sent to Bo."""
    anna, bo = add_person(1, name="Anna"), add_person(2, name="Bo")
    now = timezone.now()
    sent, hidden, waiting = (add_home(address=name) for name in ("Sent", "Hidden", "Waiting"))
    other = add_home(address="Other", site="haaglanden", place="'s-Gravenhage", municipality="Den Haag")
    add_match(anna, sent, sent_at=now)
    add_match(bo, sent, fits=False, reasons=TOO_EXPENSIVE)
    add_match(anna, hidden, fits=False, reasons=TOO_EXPENSIVE)
    add_match(bo, hidden, fits=False, reasons=WRONG_TOWN)
    add_match(anna, waiting, fits=False, reasons=TOO_EXPENSIVE)
    add_match(bo, waiting)
    add_match(bo, other, sent_at=now - timedelta(days=1), fits=False)  # sent, and then the settings changed
    return anna, bo


def test_filters(panel, two_people, add_home):
    anna, bo = (person.pk for person in two_people)
    add_home(address="Unknown")
    assert shown(panel) == ["Unknown", "Other", "Waiting", "Hidden", "Sent"]
    assert shown(panel, result="sent") == ["Other", "Sent"]
    assert shown(panel, result="hidden") == ["Hidden"]
    assert shown(panel, site="haaglanden") == ["Other"]
    assert shown(panel, person=anna) == ["Waiting", "Hidden", "Sent"]
    assert shown(panel, person=anna, result="sent") == ["Sent"]
    assert shown(panel, person=anna, result="hidden") == ["Waiting", "Hidden"]
    assert shown(panel, person=bo, result="hidden") == ["Hidden", "Sent"]
    assert shown(panel, person=bo, result="sent", site="rijnmond") == []


@pytest.mark.parametrize(
    ("text", "homes"),
    [("other", ["Other"]), ("den haag", ["Other"]), (" sent  rotterdam ", ["Sent"]), ("x", []), ("éÉN", ["Één"])],
)
def test_search_in_street_and_town(panel, two_people, add_home, text, homes):
    add_home(address="Één", place="Delft", municipality="Delft")
    assert shown(panel, q=text) == homes


def test_day_from_the_table_can_be_removed(panel, two_people):
    bo, yesterday = two_people[1].pk, timezone.localdate() - timedelta(days=1)
    link = {"person": bo, "day": yesterday, "site": "haaglanden", "result": "sent"}
    assert shown(panel, **link) == ["Other"]
    assert shown(panel, **link | {"day": timezone.localdate()}) == []
    page = text_of(panel.get("/homes/", link))
    assert f"Sent on {date_format(yesterday, 'D j M')}" in page
    assert f'href="?person={bo}&site=haaglanden&result=sent"' in page
    assert f'<input type="hidden" name="day" value="{yesterday}">' in page
    assert "Sent on" not in text_of(panel.get("/homes/", link | {"result": "hidden"}))


@pytest.mark.parametrize(
    "nonsense",
    [
        {"person": "x"},
        {"person": 99},
        {"person": 10**30},
        {"day": "99", "result": "sent", "person": "x"},
        {"site": "x"},
        {"result": "x"},
        {"page": "-1"},
        {"page": "x"},
        {"q": "%"},
        {"q": "a " * 3000},
    ],
)
def test_nonsense_in_the_address(panel, add_home, nonsense):
    add_match(add_person(), add_home(address="a%"), sent_at=timezone.now())
    assert shown(panel, **nonsense) == ["a%"]


def test_sentences_with_the_reasons_behind_a_click(panel, two_people):
    noon = timezone.localtime().replace(hour=12, minute=30)
    two_people[0].matches.exclude(sent_at=None).update(sent_at=noon, answer="applied")
    assert sentences(text_of(panel.get("/homes/", {"q": "Sent"}))) == [
        "Sent 12:30 to Anna.",
        "Anna applied.",
        "Why not the others?",
        "Bo: The rent of €1,200 is above the maximum of €900.",
    ]
    assert sentences(text_of(panel.get("/homes/", {"q": "Hidden"}))) == [
        "Fits nobody.",
        "Why not?",
        "Anna: The rent of €1,200 is above the maximum of €900.",
        "Bo: Ridderkerk is not one of the chosen towns.",
    ]
    assert sentences(text_of(panel.get("/homes/", {"q": "Waiting"})))[0] == "Fits Bo. Not sent yet."


def test_people_with_the_same_reason_share_a_line(panel, add_home):
    home = add_home()
    for number, name in enumerate(["Anna", "Bo"]):
        add_match(add_person(number, name=name), home, fits=False, reasons=TOO_EXPENSIVE)
    page = text_of(panel.get("/homes/"))
    assert sentences(page)[2:] == ["Anna and Bo: The rent of €1,200 is above the maximum of €900."]


def test_a_home_that_is_too_far_says_how_far(panel, add_home):
    values = {"kind": "work", "number": None, "distance": 14.4, "limit": 10}
    add_match(add_person(name="Anna"), add_home(), fits=False, reasons=[{"code": "too_far", "values": values}])
    found = sentences(text_of(panel.get("/homes/")))
    assert found[2:] == ["Anna: Work is 14.4 km away. The limit is 10 km."]


def test_a_person_is_named_once_for_the_same_reason(panel, add_home):
    same = [{"code": "rent", "values": {"rent": rent, "max": "900.00"}} for rent in ("1200.00", "1200.0")]
    add_match(add_person(name="Anna"), add_home(), fits=False, reasons=same)
    found = sentences(text_of(panel.get("/homes/")))
    assert found[2:] == ["Anna: The rent of €1,200 is above the maximum of €900."]


def test_one_person_is_called_by_name(panel, two_people):
    page = text_of(panel.get("/homes/", {"person": two_people[0].pk, "q": "Hidden"}))
    assert sentences(page)[0] == "Does not fit Anna." and "Bo:" not in page


def test_warnings_that_a_person_got(panel, add_home):
    add_match(add_person(name="Anna"), add_home(), warnings=[{"code": "income_not_set", "values": {}}])
    found = sentences(text_of(panel.get("/homes/")))
    assert found[:2] == ["Fits Anna. Not sent yet.", "Warnings"] and "income" in found[2]


def test_remarks_only_where_they_matter(panel, add_home):
    home, warnings = add_home(), [{"code": "income_not_set", "values": {}}]
    add_match(add_person(1), home, sent_at=timezone.now(), fits=False, reasons=TOO_EXPENSIVE)
    add_match(add_person(2), home, fits=False, reasons=WRONG_TOWN, warnings=warnings)
    page = text_of(panel.get("/homes/"))
    assert "Ridderkerk" in page and "€900" not in page and "Warnings" not in page


def test_home_that_nobody_was_there_for(panel, add_home):
    add_home()
    assert sentences(text_of(panel.get("/homes/"))) == ["Not judged for anybody."]


@pytest.mark.parametrize("gone", [{"online": False}, {"closes_at": timezone.now() - timedelta(days=1)}])
def test_home_that_is_gone(panel, add_home, gone):
    add_match(add_person(name="Anna"), add_home(**gone))
    page = text_of(panel.get("/homes/"))
    assert "Fits Anna, but the home is gone." in page and "No longer online" in page
    assert "1 home, 0 online" in page and "0 homes online" in text_of(panel.get("/"))


def test_names_are_safe(panel, add_home):
    home, warnings = add_home(address="<b>Street"), [{"code": "income_not_set", "values": {}}]
    add_match(add_person(1, name="<b>Anna</b>"), home, fits=False, reasons=TOO_EXPENSIVE)
    add_match(add_person(2, name="<b>Anna</b>"), home, warnings=warnings)
    page = panel.get("/homes/").content
    assert b"<b>Anna" not in page and b"<b>Street" not in page


def test_thirty_homes_on_a_page_and_the_filters_stay(panel, add_home):
    for _ in range(31):
        add_home()
    assert len(shown(panel, site="rijnmond")) == 30 and len(shown(panel, site="rijnmond", page=2)) == 1
    assert 'href="?site=rijnmond&page=2"' in text_of(panel.get("/homes/", {"site": "rijnmond"}))


def test_number_of_queries_does_not_grow(panel, add_home, django_assert_max_num_queries):
    people = [add_person(number) for number in range(3)]
    for person in people:
        add_place(person)
    for _ in range(12):
        home = add_home(latitude=51.9, longitude=4.4)
        for person in people:
            add_match(person, home)
    with django_assert_max_num_queries(8):
        panel.get("/homes/")


def test_result_buttons_send_the_form_and_win_from_the_old_result(panel, two_people):
    page = text_of(panel.get("/homes/", {"result": "sent"}))
    old, button = '<input type="hidden" name="result" value="sent">', '<button name="result" value="hidden"'
    assert page.index("<form class") < page.index(old) < page.index(button) < page.index("</form>", page.index(button))
    assert shown(panel, result=["sent", "hidden"]) == ["Hidden"]


def test_short_names_of_the_sites_in_the_filter(panel):
    page = text_of(panel.get("/homes/", {"site": "haaglanden"}))
    assert '<option value="haaglanden" selected>Haaglanden</option>' in page


def test_no_homes(panel):
    assert "No homes yet" in text_of(panel.get("/homes/"))
    assert "No homes with these filters" in text_of(panel.get("/homes/", {"q": "x"}))


def test_distance_for_each_person_that_the_home_fits(panel, add_home):
    anna, bo, cas, dee = (add_person(number, name=name) for number, name in enumerate(["Anna", "Bo", "Cas", "Dee"], 1))
    for person in (anna, bo, cas):
        add_place(person, latitude=51.92, longitude=4.48)
    add_place(anna, "school", latitude=51.93, longitude=4.48)
    home = add_home(latitude=51.92, longitude=4.48)
    add_match(anna, home, sent_at=timezone.now())
    add_match(bo, home)
    add_match(cas, home, fits=False, reasons=TOO_EXPENSIVE)
    add_match(dee, home)
    everybody = [text for text in sentences(text_of(panel.get("/homes/"))) if " km" in text]
    assert everybody == ["Anna: 💼 Work 0.0 km · 🎒 School 1.1 km", "Bo: 💼 Work 0.0 km"]
    assert "Bo: 💼" not in text_of(panel.get("/homes/", {"person": anna.pk}))
    assert "Anna: 💼 Work 0.0 km · 🎒 School 1.1 km" in sentences(text_of(panel.get("/")))


def test_no_distance_line_without_a_position(panel, add_home):
    person = add_person()
    add_place(person)
    add_match(person, add_home(), sent_at=timezone.now())
    page = text_of(panel.get("/homes/"))
    assert "Work" not in page and "Distance unknown" not in page
