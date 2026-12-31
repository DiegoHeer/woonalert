from datetime import datetime
from decimal import Decimal
from typing import Any

import httpx

from config.env import env
from sites.base import (
    Allocation,
    Found,
    HomeData,
    Rule,
    SiteError,
    SiteReader,
    if_readable,
    parse_rows,
    photo_address,
    position,
    reading_answer,
    rent_or_unknown,
    request_json,
)

SITE_URL = "https://www.woonnet-haaglanden.nl"
HOME_URL = f"{SITE_URL}/aanbod/nu-te-huur/te-huur/details/"
PROJECT_URL = f"{SITE_URL}/aanbod/nu-te-huur/nieuwbouwprojecten/verzameladvertenties/details/"
PAGE_SIZE = 300
MAX_PAGES = 10
ADULT_AGE = 18
NO_MAXIMUM_INCOME = 999_999

ALLOCATIONS = {
    "inschrijfduur": Allocation.WAITING_TIME,
    "loting": Allocation.LOTTERY,
    "eerste_reageerder": Allocation.FIRST_TO_RESPOND,
}
SENIOR_GROUPS = {"55_plus": 55, "65_plus": 65, "75_plus": 75}
PRIORITIES = {
    "starters": "Starters",
    "jongeren": "Jongeren",
    "minimaal65": "65-plussers",
    "binnenGemeente": "Inwoners uit de gemeente {municipality}",
    "binnenWijk": "Inwoners uit de wijk",
}
ANY_AGE = {"min": 0, "max": 999}


class Haaglanden(SiteReader):
    code = "haaglanden"
    name = "Woonnet Haaglanden"
    municipalities = (
        *("Delft", "Den Haag", "Leidschendam-Voorburg", "Midden-Delfland", "Pijnacker-Nootdorp"),
        *("Rijswijk", "Wassenaar", "Westland", "Zoetermeer"),
    )

    def fetch(self, client: httpx.Client) -> Found:
        rows = []
        for page in range(MAX_PAGES):
            parameters = {"limit": PAGE_SIZE, "page": page, "locale": "nl_NL"}
            answer = request_json(client, "GET", env.haaglanden_url, params=parameters)
            with reading_answer():
                rows += answer["data"]
                last_page = page + 1 >= answer["_metadata"]["page_count"]
            if last_page:
                break
        else:
            raise SiteError(f"More than {MAX_PAGES} pages")
        if not rows:
            raise SiteError("No homes in the answer")
        with reading_answer():
            homes = [row for row in rows if not row.get("isWoningruil")]
        return parse_rows(self.code, homes, self._parse)

    def _parse(self, row: dict) -> HomeData:
        return self._parse_project(row) if row["objectType"] == "project" else self._parse_home(row)

    def _parse_home(self, row: dict) -> HomeData:
        groups = [group["code"] for group in row["doelgroepen"]]
        if row["dwellingType"]["name"] == "Studentenwoning":
            groups.append("students")
        return HomeData(
            site=self.code,
            external_id=str(row["id"]),
            url=HOME_URL + row["urlKey"],
            address=" ".join(f"{row['street']} {row['houseNumber']} {row['houseNumberAddition'] or ''}".split()),
            place=row["city"]["name"].removesuffix(" ZH"),
            municipality=row["municipality"]["name"],
            rent=rent_or_unknown(row["netRent"]),
            bedrooms=(row["sleepingRoom"] or {}).get("amountOfRooms"),
            allocation=ALLOCATIONS.get(row["model"]["modelCategorie"]["code"], Allocation.OTHER),
            min_age=_above_adult(row["minimumAge"]) or _senior_age(groups),
            max_age=row["maximumAge"],
            other_groups=tuple(group for group in groups if group != "regulier" and group not in SENIOR_GROUPS),
            requirements=_household_rules(row, _income_rules(row)),
            priorities=_priorities(row),
            published_at=_moment(row["publicationDate"]),
            closes_at=_moment(row["closingDate"]),
            photo_url=if_readable(lambda: photo_address(SITE_URL, row["pictures"][0]["uri"])),
            **position(lambda: (row["latitude"], row["longitude"])),
        )

    def _parse_project(self, row: dict) -> HomeData:
        return HomeData(
            site=self.code,
            external_id=f"project-{row['id']}",
            url=PROJECT_URL + row["urlKey"],
            address=row["naam"],
            place=row["cities"][0]["name"].removesuffix(" ZH"),
            municipality=row["municipalities"][0]["name"],
            rent=None,
            bedrooms=max((size["amountOfRooms"] for size in row["sleepingrooms"]), default=None),
            allocation=Allocation.NEW_BUILD_PROJECT,
            min_age=_above_adult(row["minimumAge"]),
            max_age=row["maximumAge"],
            requirements=_household_rules(row),
            published_at=_moment(row["publicationDate"]),
            closes_at=_moment(row["closingDate"]),
            photo_url=if_readable(lambda: photo_address(SITE_URL, row["pictures"][0]["uri"])),
            **position(lambda: (row["latitude"], row["longitude"])),
        )


def _household_rules(row: dict, income: Rule | None = None) -> Rule | None:
    people = _limits("people", row["minimumHouseholdSize"], row["maximumHouseholdSize"])
    children = _limits("children", row["inwonendeKinderenMinimum"], row["inwonendeKinderenMaximum"])
    rules = [rule for rule in (people, children, income) if rule]
    return {"and": rules} if rules else None


def _income_rules(row: dict) -> Rule | None:
    if not row["netRent"]:
        return None
    options: list[Rule] = []
    for rule in row["relatieHuurInkomenRegels"]:
        if not Decimal(rule["huurprijs"]["min"]) <= Decimal(row["netRent"]) <= Decimal(rule["huurprijs"]["max"]):
            continue
        people = _limits("people", rule["huishoudGrootte"]["min"], rule["huishoudGrootte"]["max"])
        special = {} if _is_for_everyone(rule) else {"exception": True}
        options.append(people | _income(rule["inkomen"]) | special)
        if rule["inkomenUitzondering"] != rule["inkomen"]:
            options.append(people | _income(rule["inkomenUitzondering"]) | {"exception": True})
    return {"or": options} if options else None


def _is_for_everyone(rule: dict) -> bool:
    special_fields = ("corporatieId", "plaatsId", "aowLeeftijdAlsLeeftijdMin", "aowLeeftijdAlsLeeftijdMax")
    return rule["leeftijd"] == ANY_AGE and not any(rule[field] for field in special_fields)


def _income(limits: dict[str, str]) -> Rule:
    income: Rule = {"min_income": int(Decimal(limits["min"]))}
    if Decimal(limits["max"]) < NO_MAXIMUM_INCOME:
        income["max_income"] = int(Decimal(limits["max"]))
    return income


def _limits(what: str, minimum: int | None, maximum: int | None) -> dict[str, Any]:
    limits = {f"min_{what}": minimum or None, f"max_{what}": maximum}
    return {name: value for name, value in limits.items() if value is not None}


def _priorities(row: dict) -> Rule | None:
    names = [_priority_name(rule["code"], row["municipality"]["name"]) for rule in row["sorteringBeleidsregels"]]
    return {"and": [{"name": name} for name in dict.fromkeys(names)]} if names else None


def _priority_name(code: str, municipality: str) -> str:
    if code.lower().startswith("doorstroming"):
        return "Doorstromers"
    return PRIORITIES.get(code, code).format(municipality=municipality)


def _senior_age(groups: list[str]) -> int | None:
    return min((SENIOR_GROUPS[group] for group in groups if group in SENIOR_GROUPS), default=None)


def _above_adult(age: int | None) -> int | None:
    return age if age and age > ADULT_AGE else None


def _moment(text: str | None) -> datetime | None:
    return datetime.fromisoformat(text) if text else None
