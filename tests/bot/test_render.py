from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from django.utils.translation import override

from bot.render import describe, distances, home_message, list_messages
from homes.models import Match
from homes.rules import Note
from sites.base import Allocation
from tests.bot.conftest import add_match, add_place

NEAR = {"latitude": 51.91374023, "longitude": 4.43329391}
FAR = {"latitude": 51.84334913, "longitude": 4.31420062}
LIMITS = {"min": 2, "max": 4}
NOTES = [
    Note("closed"),
    Note("place", {"place": "Delft"}),
    Note("rent", {"rent": "1000.50", "max": "960.00"}),
    Note("bedrooms", {"bedrooms": 1, "min": 2}),
    Note("large_family", {"min": 5}),
    Note("too_far", {"kind": "work", "number": None, "distance": 10.1, "limit": 10}),
    Note("unknown_distance"),
    Note("people", LIMITS),
    Note("children", LIMITS),
    Note("income", {"min": 30251, "max": 53305}),
    Note("age", {"min": 55, "max": None}),
    Note("unknown_place", {"place": "Nergenshuizen"}),
    Note("unknown_rent"),
    Note("unknown_bedrooms"),
    Note("unknown_group", {"group": "students"}),
    Note("unknown_condition", {"text": "iets"}),
    Note("income_not_set"),
    Note("age_not_set"),
    Note("age_unsure", LIMITS),
    Note("age_unsure", {"min": 55, "max": None}),
    Note("special_case"),
    Note("lower_chance", {"what": "people", **LIMITS}),
    Note("priority_for", {"text": "Starters"}),
    Note("priority_unsure", {"what": "income_not_set"}),
    Note("priority_unsure", {"what": "age_not_set"}),
    Note("priority_unsure", {"what": "age_unsure", **LIMITS}),
    Note("priority_unsure", {"what": "special_case"}),
]


@pytest.mark.parametrize("note", NOTES, ids=lambda note: note.code)
def test_every_note_code_has_english_and_dutch_text(note):
    texts = []
    for language in ("en", "nl"):
        with override(language):
            texts.append(describe(note))
    assert all(texts)
    assert texts[0] != texts[1]


def test_all_texts_are_translated():
    entries = Path("locale/nl/LC_MESSAGES/django.po").read_text().split("\n\n")[1:]
    assert entries
    for entry in entries:
        assert not entry.rstrip().endswith('msgstr ""'), entry
        assert "#, fuzzy" not in entry


@pytest.mark.parametrize(
    ("language", "limits", "text"),
    [
        ("en", {"min": 30251, "max": 53305}, "income: €30,251 to €53,305 a year"),
        ("nl", {"min": 30251, "max": 53305}, "inkomen: € 30.251 tot en met € 53.305 per jaar"),
        ("nl", {"min": 0, "max": 41050}, "inkomen: maximaal € 41.050 per jaar"),
        ("en", {"min": 53306, "max": None}, "income: €53,306 or more a year"),
    ],
)
def test_income_limits_in_words(language, limits, text):
    with override(language):
        assert describe(Note("income", limits)) == text


def test_home_message(person, add_home):
    home = add_home(place="Kralingen <3", closes_at=datetime(2027, 1, 5, 19, 0, tzinfo=UTC))
    notes = [
        {"code": "lower_chance", "values": {"what": "people", "min": 3, "max": None}},
        {"code": "lower_chance", "values": {"what": "income", "min": None, "max": 41050}},
        {"code": "priority_for", "values": {"text": "Voorrang voor urgenten"}},
        {"code": "special_case", "values": {}},
    ]
    match = Match.objects.create(person=person, home=home, fits=True, warnings=notes)
    text, keyboard = home_message(match)
    assert text.splitlines() == [
        "🏠 <b>Voorbeeldstraat 1, Kralingen &lt;3</b> (Rotterdam)",
        "€959.71 basic rent · 2 bedrooms · lottery",
        "⏰ React before Tue 5 Jan 20:00",
        "⚠️ A special rule applies. Check if it is for you.",
        "ℹ️ Lower chance. These people go first: household: 3 or more; income: up to €41,050 a year",
        "ℹ️ Priority for: urgenten",
    ]
    assert [button.text for row in keyboard.inline_keyboard for button in row] == [
        "Open home",
        "I applied",
        "Not for me",
    ]


def test_home_without_warnings_says_it_fits(person, add_home):
    match = Match.objects.create(person=person, home=add_home(), fits=True)
    assert "✅ Fits your settings" in home_message(match)[0]


def test_unknown_rent_and_studio_in_words(person, add_home):
    home = add_home(rent=None, bedrooms=0, allocation=Allocation.DIRECT_KANS)
    text = home_message(Match(person=person, home=home, fits=True))[0]
    assert "rent unknown · studio · DirectKans" in text


def test_forty_homes_are_split_under_4096_characters(person, add_home):
    homes = [add_home(url="https://example.com/" + "x" * 150, rent=Decimal(900)) for _ in range(40)]
    matches = [Match(person=person, home=home, fits=True) for home in homes]
    messages = list_messages(matches, "40 homes")
    assert len(messages) > 1
    assert all(len(text) <= 4096 for text, _ in messages)
    assert [match for _, part in messages for match in part] == matches


@pytest.mark.parametrize(
    ("codes", "end"),
    [
        ([], "lottery"),
        (["priority_for"], "lottery"),
        (["lower_chance"], "lottery · lower chance"),
        (["unknown_rent", "lower_chance"], "lottery · lower chance ⚠️"),
    ],
)
def test_list_only_marks_homes_that_need_attention(person, add_home, codes, end):
    warnings = [{"code": code, "values": {}} for code in codes]
    match = Match(person=person, home=add_home(), fits=True, warnings=warnings)
    assert list_messages([match], "Homes")[0][0].endswith(end)


def test_message_shows_the_distance_under_the_facts(person, add_home):
    add_place(person)
    add_place(person, "school", **NEAR)
    text = home_message(Match(person=person, home=add_home(**NEAR), fits=True))[0]
    assert text.splitlines()[2] == "💼 Work 3.3 km · 🎒 School 0.0 km"


def test_distance_in_dutch(person, add_home):
    add_place(person)
    with override("nl"):
        assert distances(Match(person=person, home=add_home(**NEAR))) == "💼 Werk 3,3 km"


@pytest.mark.parametrize(("exact", "shown"), [(14.36, "14 km"), (14.9, "15 km"), (9.94, "9.9 km"), (9.96, "10 km")])
def test_far_distances_have_no_decimals(person, add_home, monkeypatch, exact, shown):
    monkeypatch.setattr("bot.render.kilometres", lambda *_points: exact)
    add_place(person)
    assert distances(Match(person=person, home=add_home(**FAR))) == f"💼 Work {shown}"


def test_two_places_of_one_kind_get_a_number(person, add_home):
    for kind in ("school", "work", "school"):
        add_place(person, kind, **NEAR)
    line = distances(Match(person=person, home=add_home(**NEAR)))
    assert line == "🎒 School 1 0.0 km · 💼 Work 0.0 km · 🎒 School 2 0.0 km"


def test_home_without_a_position_has_an_unknown_distance(person, add_home):
    add_place(person)
    assert distances(Match(person=person, home=add_home())) == "📍 Distance unknown"


def test_no_places_no_distance_line(person, add_home):
    assert distances(Match(person=person, home=add_home(**NEAR))) == ""


def test_list_shows_the_distance_of_each_home(person, add_home):
    add_place(person)
    match = Match(person=person, home=add_home(**NEAR), fits=True)
    assert list_messages([match], "Homes")[0][0].splitlines()[-1] == "💼 Work 3.3 km"


def test_a_list_asks_the_places_once(person, add_home, django_assert_num_queries):
    add_place(person)
    for _ in range(3):
        add_match(person, add_home(**NEAR))
    with django_assert_num_queries(2):  # the homes, and the places
        list_messages(person.matches.select_related("home"), "Homes")


def test_long_list_with_five_places_is_split_too(person, add_home):
    for _ in range(5):
        add_place(person)
    matches = [Match(person=person, home=add_home(**NEAR), fits=True) for _ in range(40)]
    messages = list_messages(matches, "40 homes")
    assert all(len(text) <= 4096 for text, _ in messages)
    assert [match for _, part in messages for match in part] == matches


def test_too_far_in_words():
    note = Note("too_far", {"kind": "school", "number": 2, "distance": 10.1, "limit": 10})
    assert describe(note) == "School 2 is 10.1 km away. The limit is 10 km."
    with override("nl"):
        assert describe(note) == "School 2 is 10,1 km ver. De grens is 10 km."
