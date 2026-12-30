import re

from sites.base import Rule

AOW_AGE = 67

RANGE = r"(?:minimaal (?P<min>\d+))?(?: en )?(?:maximaal (?P<max>\d+))?"
RANGES = {
    "people": re.compile(rf"een huishouden van {RANGE} perso(?:on|nen)"),
    "children": re.compile(rf"{RANGE} kind(?:eren)? jonger dan 18 jaar"),
    "age": re.compile(rf"een leeftijd van {RANGE} jaar"),
}
AGE_LIMIT = re.compile(r"een (?P<side>minimum|maximum) leeftijd van (?P<age>\d+) jaar|(?P<senior>\d+)-plussers")
FAMILY = "Gezinnen met kinderen en eenoudergezinnen (een gezin heeft minimaal 1 kind jonger dan 18 jaar)"
NO_CHILDREN = re.compile(r"zonder meeverhuizende kinderen(?: jonger dan 18 jaar)?")
INCOME = re.compile(
    r"een huishouden van (?P<people>\d+) perso(?:on|nen)(?P<or_more> of meer)?"
    r"(?P<assets> met eigen vermogen, ouder dan de AOW-leeftijd)?"
    r" en inkomen(?: vanaf € (?P<min>[\d.]+),-)?(?: t/m € (?P<max>[\d.]+),-)? per jaar"
    r"(?: en (?P<aow>jonger|ouder) dan de AOW-leeftijd)?"
)


def read_condition(text: str) -> Rule | None:
    """Turn a Dutch condition into limits. None when any part of the text is not understood."""
    if text == FAMILY:
        return {"min_children": 1}
    if NO_CHILDREN.fullmatch(text):
        return {"max_children": 0}
    return _read_income(text) or _read_age_limit(text) or _read_range(text)


def _read_income(text: str) -> Rule | None:
    if not (found := INCOME.fullmatch(text)):
        return None
    people = int(found["people"])
    limits: Rule = {"min_people": people}
    if not found["or_more"]:
        limits["max_people"] = people
    if found["min"]:
        limits["min_income"] = _euros(found["min"])
    if found["max"]:
        limits["max_income"] = _euros(found["max"])
    if found["aow"] == "jonger":
        limits["max_age"] = AOW_AGE - 1
    if found["aow"] == "ouder" or found["assets"]:
        limits["min_age"] = AOW_AGE
    if found["assets"]:
        limits["exception"] = True
    return limits


def _read_age_limit(text: str) -> Rule | None:
    if not (found := AGE_LIMIT.fullmatch(text)):
        return None
    if found["side"] == "maximum":
        return {"max_age": int(found["age"])}
    return {"min_age": int(found["age"] or found["senior"])}


def _read_range(text: str) -> Rule | None:
    for what, pattern in RANGES.items():
        if found := pattern.fullmatch(text):
            limits = {f"{side}_{what}": int(found[side]) for side in ("min", "max") if found[side]}
            return limits or None
    return None


def _euros(text: str) -> int:
    return int(text.replace(".", ""))
