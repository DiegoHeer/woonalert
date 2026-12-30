from datetime import datetime
from decimal import Decimal
from typing import Any

import httpx

from config.env import env
from sites.base import Allocation, HomeData, Rule, SiteError, SiteReader, parse_rows, rent_or_unknown, request_json

HOME_URL = "https://www.woonnet-haaglanden.nl/aanbod/nu-te-huur/te-huur/details/"
PROJECT_URL = "https://www.woonnet-haaglanden.nl/aanbod/nu-te-huur/nieuwbouwprojecten/verzameladvertenties/details/"
PAGE_SIZE = 300
MAX_PAGES = 10
ADULT_AGE = 18

ALLOCATIONS = {
    "inschrijfduur": Allocation.WAITING_TIME,
    "loting": Allocation.LOTTERY,
    "eerste_reageerder": Allocation.FIRST_TO_RESPOND,
}
SENIOR_GROUPS = {"55_plus", "65_plus", "75_plus"}


class Haaglanden(SiteReader):
    code = "haaglanden"
    name = "Woonnet Haaglanden"
    municipalities = (
        *("Delft", "Den Haag", "Leidschendam-Voorburg", "Midden-Delfland", "Pijnacker-Nootdorp"),
        *("Rijswijk", "Wassenaar", "Westland", "Zoetermeer"),
    )

    def fetch(self, client: httpx.Client) -> list[HomeData]:
        rows = []
        for page in range(MAX_PAGES):
            parameters = {"limit": PAGE_SIZE, "page": page, "locale": "nl_NL"}
            answer = request_json(client, "GET", env.haaglanden_url, params=parameters)
            try:
                rows += [row for row in answer["data"] if not row.get("isWoningruil")]
                pages = answer.get("_metadata", {}).get("page_count", 1)
            except (KeyError, TypeError, AttributeError) as error:
                raise SiteError(f"Unexpected answer: {error!r}") from error
            if page + 1 >= pages:
                break
        return parse_rows(self.code, rows, self._parse)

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
            min_age=_above_adult(row["minimumAge"]),
            max_age=row["maximumAge"],
            other_groups=tuple(group for group in groups if group != "regulier" and group not in SENIOR_GROUPS),
            requirements=_household_rules(row, _income_rules(row)),
            priorities=_priorities(row),
            published_at=_moment(row["publicationDate"]),
            closes_at=_moment(row["closingDate"]),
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
            closes_at=_moment(row["einddatumAanmelden"] or row["closingDate"]),
        )


def _household_rules(row: dict, income: Rule | None = None) -> Rule | None:
    people = _limits("people", row["minimumHouseholdSize"], row["maximumHouseholdSize"])
    children = _limits("children", row["inwonendeKinderenMinimum"], row["inwonendeKinderenMaximum"])
    rules = [rule for rule in (people, children, income) if rule]
    return {"and": rules} if rules else None


def _income_rules(row: dict) -> Rule | None:
    options: list[Rule] = []
    for rule in row["relatieHuurInkomenRegels"]:
        if not Decimal(rule["huurprijs"]["min"]) <= Decimal(row["netRent"]) <= Decimal(rule["huurprijs"]["max"]):
            continue
        people = _limits("people", rule["huishoudGrootte"]["min"], rule["huishoudGrootte"]["max"])
        options.append(people | _income(rule["inkomen"]))
        if rule["inkomenUitzondering"] != rule["inkomen"]:
            options.append(people | _income(rule["inkomenUitzondering"]) | {"exception": True})
    return {"or": options} if options else None


def _income(limits: dict[str, str]) -> Rule:
    return {"min_income": int(Decimal(limits["min"])), "max_income": int(Decimal(limits["max"]))}


def _limits(what: str, minimum: int | None, maximum: int | None) -> dict[str, Any]:
    limits = {f"min_{what}": minimum or None, f"max_{what}": maximum}
    return {name: value for name, value in limits.items() if value is not None}


def _priorities(row: dict) -> Rule | None:
    names = {
        "starters": "Starters",
        "binnenGemeente": f"Inwoners uit de gemeente {row['municipality']['name']}",
        "binnenWijk": "Inwoners uit de wijk",
    }
    active = [rule["code"] for rule in row["sorteringBeleidsregels"]]
    rules: list[Rule] = [{"name": name} for code, name in names.items() if code in active]
    return {"and": rules} if rules else None


def _above_adult(age: int | None) -> int | None:
    return age if age and age > ADULT_AGE else None


def _moment(text: str | None) -> datetime | None:
    return datetime.fromisoformat(text) if text else None
