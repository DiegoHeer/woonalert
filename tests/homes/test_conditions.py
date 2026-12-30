import pytest

from homes.conditions import AOW_AGE, read_condition


@pytest.mark.parametrize(
    ("text", "limits"),
    [
        (
            "een huishouden van 1 persoon en inkomen vanaf € 30.251,- t/m € 53.305,- per jaar"
            " en jonger dan de AOW-leeftijd",
            {"min_people": 1, "max_people": 1, "min_income": 30251, "max_income": 53305, "max_age": AOW_AGE - 1},
        ),
        (
            "een huishouden van 2 personen of meer en inkomen t/m € 39.725,- per jaar en ouder dan de AOW-leeftijd",
            {"min_people": 2, "max_income": 39725, "min_age": AOW_AGE},
        ),
        (
            "een huishouden van 2 personen of meer en inkomen vanaf € 58.864,- per jaar",
            {"min_people": 2, "min_income": 58864},
        ),
        (
            "een huishouden van 1 persoon met eigen vermogen, ouder dan de AOW-leeftijd"
            " en inkomen t/m € 53.305,- per jaar",
            {"min_people": 1, "max_people": 1, "max_income": 53305, "min_age": AOW_AGE, "exception": True},
        ),
        ("een huishouden van minimaal 3 en maximaal 4 personen", {"min_people": 3, "max_people": 4}),
        ("een huishouden van minimaal 3 personen", {"min_people": 3}),
        ("een huishouden van maximaal 1 persoon", {"max_people": 1}),
        ("minimaal 1 kind jonger dan 18 jaar", {"min_children": 1}),
        ("minimaal 1 en maximaal 2 kinderen jonger dan 18 jaar", {"min_children": 1, "max_children": 2}),
        ("maximaal 1 kind jonger dan 18 jaar", {"max_children": 1}),
        ("zonder meeverhuizende kinderen", {"max_children": 0}),
        ("zonder meeverhuizende kinderen jonger dan 18 jaar", {"max_children": 0}),
        (
            "Gezinnen met kinderen en eenoudergezinnen (een gezin heeft minimaal 1 kind jonger dan 18 jaar)",
            {"min_children": 1},
        ),
        ("een leeftijd van minimaal 21 en maximaal 27 jaar", {"min_age": 21, "max_age": 27}),
        ("een minimum leeftijd van 55 jaar", {"min_age": 55}),
        ("een maximum leeftijd van 27 jaar", {"max_age": 27}),
        ("65-plussers", {"min_age": 65}),
    ],
)
def test_known_text_becomes_limits(text, limits):
    assert read_condition(text) == limits


@pytest.mark.parametrize(
    "text",
    [
        "Inwoners uit de gemeente 'Nissewaard'",
        "Voorrang voor urgenten",
        "een huishouden van 1 persoon en inkomen vanaf € 30.251,- per jaar en een huisdier",
        "een huishouden van personen",
        "Gezinnen met kinderen of zwangeren (een gezin heeft minimaal 1 kind jonger dan 18 jaar)",
        "",
    ],
)
def test_text_that_is_not_fully_understood_is_unknown(text):
    assert read_condition(text) is None
