from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from django.utils.translation import override

from bot.render import describe, home_message, list_messages
from homes.models import Match
from homes.rules import Note
from sites.base import Allocation

LIMITS = {"min": 2, "max": 4}
NOTES = [
    Note("closed"),
    Note("place", {"place": "Delft"}),
    Note("rent", {"rent": "1000.50", "max": "960.00"}),
    Note("bedrooms", {"bedrooms": 1, "min": 2}),
    Note("large_family", {"min": 5}),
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
