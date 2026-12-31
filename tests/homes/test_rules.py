from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from homes.rules import Note, Outcome, PlaceLimit, Preferences, evaluate, facts_about, judge
from sites.base import Allocation, HomeData, Rule

NOW = datetime(2027, 1, 15, 20, 1, tzinfo=ZoneInfo("Europe/Amsterdam"))

PERSON = Preferences(
    municipalities=frozenset({"Rotterdam", "Den Haag"}),
    max_rent=Decimal("1263.32"),
    min_bedrooms=1,
    income=45_000,
    people=1,
    children=0,
    birth_year=1990,
)
HOME = HomeData(
    site="rijnmond",
    external_id="1",
    url="https://example.com/1",
    address="Voorbeeldstraat 1",
    place="Rotterdam",
    municipality="Rotterdam",
    rent=Decimal("900"),
    bedrooms=2,
    allocation=Allocation.WAITING_TIME,
)
PASSES: Rule = {"max_people": 1}
FAILS: Rule = {"min_people": 2}
UNCLEAR: Rule = {"name": "Voorrang voor urgenten"}


def outcome(rule: Rule | None, person: Preferences = PERSON) -> Outcome:
    return evaluate(rule, facts_about(person, NOW)).outcome


def codes(notes: list[Note]) -> list[str]:
    return [note.code for note in notes]


@pytest.mark.parametrize(
    ("rule", "expected"),
    [
        (None, Outcome.PASS),
        (PASSES, Outcome.PASS),
        (FAILS, Outcome.FAIL),
        (UNCLEAR, Outcome.UNKNOWN),
        ({"and": [PASSES, UNCLEAR]}, Outcome.UNKNOWN),
        ({"and": [PASSES, UNCLEAR, FAILS]}, Outcome.FAIL),
        ({"or": [FAILS, UNCLEAR, PASSES]}, Outcome.PASS),
        ({"or": [FAILS, UNCLEAR]}, Outcome.UNKNOWN),
        ({"or": [FAILS, FAILS]}, Outcome.FAIL),
        ({"and": [PASSES], "or": [FAILS]}, Outcome.FAIL),
        (PASSES | {"exception": True}, Outcome.UNKNOWN),
        (FAILS | {"exception": True}, Outcome.FAIL),
    ],
)
def test_rule_tree(rule, expected):
    assert outcome(rule) == expected


@pytest.mark.parametrize(
    ("income", "expected"), [(30_250, "FAIL"), (30_251, "PASS"), (53_305, "PASS"), (53_306, "FAIL"), (None, "UNKNOWN")]
)
def test_income_limits_include_their_own_value(income, expected):
    rule: Rule = {"min_income": 30_251, "max_income": 53_305}
    assert outcome(rule, replace(PERSON, income=income)) == Outcome[expected]


@pytest.mark.parametrize(
    ("birth_year", "expected"), [(1998, "FAIL"), (1999, "UNKNOWN"), (2000, "PASS"), (None, "UNKNOWN")]
)
def test_age_is_unknown_when_the_birthday_decides(birth_year, expected):
    assert outcome({"max_age": 27}, replace(PERSON, birth_year=birth_year)) == Outcome[expected]


def test_failed_group_tells_the_limit_for_this_household():
    brackets: Rule = {
        "or": [
            {"min_people": 2, "max_income": 58_863},
            {"min_people": 1, "max_people": 1, "max_income": 53_305},
        ]
    }
    answer = evaluate(brackets, facts_about(replace(PERSON, income=55_000), NOW))
    assert answer.notes == (Note("income", {"min": None, "max": 53_305}),)


def test_good_home_fits_without_notes():
    verdict = judge(HOME, PERSON, NOW)
    assert (verdict.fits, verdict.reasons, verdict.warnings) == (True, [], [])


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"municipality": "Delft"}, "place"),
        ({"rent": Decimal("1263.33")}, "rent"),
        ({"bedrooms": 0}, "bedrooms"),
        ({"min_age": 55}, "age"),
        ({"large_family": True}, "large_family"),
        ({"closes_at": NOW - timedelta(minutes=1)}, "closed"),
        ({"requirements": {"min_income": 53_306}}, "income"),
        ({"requirements": {"min_children": 1}}, "children"),
    ],
)
def test_home_that_certainly_does_not_fit_is_hidden(change, reason):
    verdict = judge(replace(HOME, **change), PERSON, NOW)
    assert (verdict.fits, codes(verdict.reasons)) == (False, [reason])


@pytest.mark.parametrize(
    ("change", "warning"),
    [
        ({"municipality": None}, "unknown_place"),
        ({"rent": None}, "unknown_rent"),
        ({"bedrooms": None}, "unknown_bedrooms"),
        ({"other_groups": ("students",)}, "unknown_group"),
        ({"requirements": UNCLEAR}, "unknown_condition"),
        ({"requirements": {"max_income": 53_305, "exception": True}}, "special_case"),
        ({"priorities": {"and": [{"name": "Inwoners uit de gemeente 'Rotterdam'"}]}}, "priority_for"),
        ({"priorities": {"and": [{"name": "minimaal 1 kind jonger dan 18 jaar"}]}}, "lower_chance"),
    ],
)
def test_home_with_something_unsure_is_sent_with_a_warning(change, warning):
    verdict = judge(replace(HOME, **change), PERSON, NOW)
    assert (verdict.fits, codes(verdict.warnings)) == (True, [warning])


def test_rent_on_the_maximum_fits():
    assert judge(replace(HOME, rent=Decimal("1263.32")), PERSON, NOW).fits


def test_no_maximum_rent_means_every_rent_fits():
    assert judge(replace(HOME, rent=Decimal("3000")), replace(PERSON, max_rent=None), NOW).fits


def test_big_family_home_fits_five_people():
    assert judge(replace(HOME, large_family=True), replace(PERSON, people=5, children=3), NOW).fits


def test_hidden_home_lists_every_reason():
    verdict = judge(replace(HOME, municipality="Delft", bedrooms=0), PERSON, NOW)
    assert codes(verdict.reasons) == ["place", "bedrooms"]


def test_every_priority_is_judged_on_its_own():
    priorities: Rule = {"and": [FAILS, UNCLEAR, PASSES]}
    warnings = judge(replace(HOME, priorities=priorities), PERSON, NOW).warnings
    assert warnings == [
        Note("lower_chance", {"what": "people", "min": 2, "max": None}),
        Note("priority_for", {"text": "Voorrang voor urgenten"}),
    ]


def test_no_income_or_birth_year_still_fits_with_one_warning_each():
    rule: Rule = {"and": [{"max_income": 53_305}, {"max_income": 60_000}, {"max_age": 66}]}
    verdict = judge(replace(HOME, requirements=rule), replace(PERSON, income=None, birth_year=None), NOW)
    assert (verdict.fits, codes(verdict.warnings)) == (True, ["income_not_set", "age_not_set"])


def test_doubt_about_a_priority_is_not_doubt_about_a_condition():
    priorities: Rule = {"and": [{"min_age": 65}]}
    verdict = judge(replace(HOME, priorities=priorities), replace(PERSON, birth_year=None), NOW)
    assert verdict.warnings == [Note("priority_unsure", {"what": "age_not_set"})]


NEAR_HOME = replace(HOME, latitude=51.91374023, longitude=4.43329391)  # 3.3 km from the work
WORK = PlaceLimit(kind="work", number=None, point=(51.92272076, 4.47920127), limit=10)
SCHOOL = PlaceLimit(kind="school", number=2, point=(51.91374023, 4.43329391), limit=1)


def judge_with(*places: PlaceLimit, home: HomeData = NEAR_HOME):
    return judge(home, replace(PERSON, places=places), NOW)


@pytest.mark.parametrize(("limit", "fits"), [(3, False), (4, True)])
def test_limit_of_a_place(limit, fits):
    assert judge_with(replace(WORK, limit=limit)).fits is fits


def test_a_distance_equal_to_the_limit_fits(monkeypatch):
    monkeypatch.setattr("homes.rules.kilometres", lambda *_points: 10.0)
    assert judge_with(WORK).fits


def test_just_beyond_the_limit_never_reads_as_equal(monkeypatch):
    monkeypatch.setattr("homes.rules.kilometres", lambda *_points: 10.04)
    values = {"kind": "work", "number": None, "distance": 10.1, "limit": 10}
    assert judge_with(WORK).reasons == [Note("too_far", values)]


def test_only_the_place_that_is_too_far_is_a_reason():
    verdict = judge_with(SCHOOL, replace(WORK, limit=3))
    assert [note.values["kind"] for note in verdict.reasons] == ["work"]


def test_every_place_that_is_too_far_is_a_reason(monkeypatch):
    monkeypatch.setattr("homes.rules.kilometres", lambda *_points: 50.0)
    assert codes(judge_with(SCHOOL, WORK).reasons) == ["too_far", "too_far"]


def test_unknown_distance_with_limits_is_one_warning():
    verdict = judge_with(SCHOOL, WORK, home=HOME)
    assert verdict.fits
    assert codes(verdict.warnings) == ["unknown_distance"]


def test_unknown_distance_without_a_limit_is_no_warning():
    assert judge_with(home=HOME).warnings == []
