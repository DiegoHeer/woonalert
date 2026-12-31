from dataclasses import replace
from datetime import datetime
from html import unescape
from typing import Any
from zoneinfo import ZoneInfo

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
    position,
    reading_answer,
    rent_or_unknown,
    request_json,
)

HOME_URL = "https://www.woonnetrijnmond.nl/nl-NL/aanbod/advertentie/"
AMSTERDAM = ZoneInfo("Europe/Amsterdam")
PAGE_SIZE = 100
MAX_PAGES = 20
NICE_TO_HAVE = {"photos", "geoPosition"}
UNKNOWN_CONDITION: Rule = {"name": "Onbekende voorwaarde"}

HOMES_QUERY = """
query($first: Int, $after: String, $filter: HousingWherePublicationFilterInput) {
  housingPublications(orderBy: STARTDATE_ASC, locale: "nl-NL", filter: $filter) {
    nodes(first: $first, after: $after) {
      pageInfo { hasNextPage endCursor }
      edges { node {
        id startTime allocationProcess { name }
        unit {
          slug { value } basicRent { exact } numberOfBedrooms { exact } suitability
          photos(size: PRESENTATION) { edges { node { url } } }
          location { addressLine1 addressLine2 geoPosition { latitude longitude } }
        }
      } }
    }
  }
}
"""
HOMES_FILTER = {"or": [{"unitUsageType": {"eq": "STANDARD"}}, {"unitUsageType": {"eq": "CLUSTER"}}]}


def _rule_fields(depth: int) -> str:
    if depth == 0:
        return "name"
    deeper = _rule_fields(depth - 1)
    return f"name and {{ {deeper} }} or {{ {deeper} }}"


RULES_QUERY = f"""
query($publicationId: ID!) {{
  housingPublicationMatchRules(input: {{publicationId: $publicationId}}, locale: "nl-NL") {{
    publication {{
      requirementMatchRules {{ {_rule_fields(4)} }}
      priorityMatchRules {{ {_rule_fields(4)} }}
    }}
  }}
}}
"""

ALLOCATIONS = {
    "Inschrijfduur": Allocation.WAITING_TIME,
    "WoningLoting": Allocation.LOTTERY,
    "DirectKans": Allocation.DIRECT_KANS,
    "Wens&Wacht": Allocation.WISH_AND_WAIT,
    "ExternAanbod": Allocation.OUTSIDE_LANDLORD,
}

GROUPS: dict[str, dict[str, Any]] = {
    "NONE": {},
    "NO_PREFERENCE": {},
    "SENIORS55_PLUS": {"min_age": 55},
    "SENIORS65_PLUS": {"min_age": 65},
    "SENIORS75_PLUS": {"min_age": 75},
    "YOUNG_PEOPLE_UP_TO20": {"max_age": 20},
    "YOUNG_PEOPLE21_UP_TO27": {"min_age": 21, "max_age": 27},
    "BIG_FAMILY": {"large_family": True},
}

PLACES = {
    "Albrandswaard": ("Poortugaal", "Rhoon"),
    "Barendrecht": ("Barendrecht",),
    "Capelle aan den IJssel": ("Capelle aan den IJssel",),
    "Krimpen aan den IJssel": ("Krimpen aan den IJssel",),
    "Lansingerland": ("Bergschenhoek", "Berkel en Rodenrijs", "Bleiswijk"),
    "Maassluis": ("Maassluis",),
    "Nissewaard": ("Abbenbroek", "Geervliet", "Heenvliet", "Hekelingen", "Simonshaven", "Spijkenisse", "Zuidland"),
    "Ridderkerk": ("Ridderkerk", "Rijsoord", "Oostendam"),
    "Rotterdam": ("Rotterdam", "Hoek van Holland", "Hoogvliet", "Hoogvliet Rotterdam", "Pernis", "Rozenburg"),
    "Schiedam": ("Schiedam",),
    "Vlaardingen": ("Vlaardingen",),
    "Voorne aan Zee": (
        *("Brielle", "Hellevoetsluis", "Nieuwenhoorn", "Oostvoorne", "Oudenhoorn"),
        *("Rockanje", "Tinte", "Vierpolders", "Zwartewaal"),
    ),
}
MUNICIPALITY_OF = {place: municipality for municipality, places in PLACES.items() for place in places}


class Rijnmond(SiteReader):
    code = "rijnmond"
    name = "Woonnet Rijnmond"
    municipalities = tuple(PLACES)
    rules_per_home = True

    def fetch(self, client: httpx.Client) -> Found:
        rows, cursor = [], None
        for _ in range(MAX_PAGES):
            variables = {"first": PAGE_SIZE, "after": cursor, "filter": HOMES_FILTER}
            answer = self._query(client, HOMES_QUERY, variables)
            with reading_answer():
                page = answer["housingPublications"]["nodes"]
                rows += [edge["node"] for edge in page["edges"]]
                more = page["pageInfo"]["hasNextPage"]
                cursor = page["pageInfo"].get("endCursor")
            if not more:
                break
        else:
            raise SiteError(f"More than {MAX_PAGES} pages")
        if not rows:
            raise SiteError("No homes in the answer")
        return parse_rows(self.code, rows, self._parse)

    def with_rules(self, client: httpx.Client, home: HomeData) -> HomeData:
        answer = self._query(client, RULES_QUERY, {"publicationId": home.external_id})
        with reading_answer():
            rules = answer["housingPublicationMatchRules"]["publication"]
            return replace(
                home,
                requirements=_clean(rules["requirementMatchRules"]),
                priorities=_clean(rules["priorityMatchRules"]),
            )

    def _query(self, client: httpx.Client, query: str, variables: dict) -> dict:
        headers = {"x-ec-tenant-id": "woonnetrijnmond"}
        answer = request_json(
            client, "POST", env.rijnmond_url, headers=headers, json={"query": query, "variables": variables}
        )
        with reading_answer():
            errors = [error for error in answer.get("errors") or [] if NICE_TO_HAVE.isdisjoint(error.get("path") or [])]
            if errors:
                raise SiteError(f"GraphQL: {errors[0].get('message')}")
            return answer["data"]

    def _parse(self, row: dict) -> HomeData:
        unit = row["unit"]
        place = unit["location"]["addressLine2"]
        point = unit["location"].get("geoPosition")
        group = unit["suitability"] or "NONE"
        allocation = ALLOCATIONS.get(row["allocationProcess"]["name"], Allocation.OTHER)
        published_at = datetime.fromisoformat(row["startTime"])
        return HomeData(
            site=self.code,
            external_id=row["id"],
            url=HOME_URL + unit["slug"]["value"],
            address=" ".join(unit["location"]["addressLine1"].split()),
            place=place,
            municipality=MUNICIPALITY_OF.get(place),
            rent=rent_or_unknown((unit["basicRent"] or {}).get("exact")),
            bedrooms=(unit["numberOfBedrooms"] or {}).get("exact"),
            allocation=allocation,
            published_at=published_at,
            closes_at=_directkans_end(published_at) if allocation is Allocation.DIRECT_KANS else None,
            photo_url=if_readable(lambda: unit["photos"]["edges"][0]["node"]["url"]),
            **position(lambda: (point["latitude"], point["longitude"])),
            **GROUPS.get(group, {"other_groups": (group.lower(),)}),
        )


def _directkans_end(published_at: datetime) -> datetime:
    return published_at.astimezone(AMSTERDAM).replace(hour=20, minute=15, second=0, microsecond=0)


def _clean(rule: dict | None) -> Rule | None:
    if not rule:
        return None
    clean: Rule = {}
    if rule.get("name"):
        clean["name"] = " ".join(unescape(rule["name"]).split())
    for kind in ("and", "or"):
        if rule.get(kind):
            clean[kind] = [_clean(part) or UNKNOWN_CONDITION for part in rule[kind]]
    return clean or None
