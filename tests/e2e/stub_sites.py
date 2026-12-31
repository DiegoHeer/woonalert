"""Serves the saved site answers and one address, so end-to-end tests never touch the real services."""

import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

FIXTURES = Path("/fixtures")
NO_RULES = {"name": None, "and": None, "or": None}


COOLSINGEL = {
    "id": "adr-2b8ff43ab15e2797010d826e22b3ff80",
    "weergavenaam": "Coolsingel 40, 3011AD Rotterdam",
    "centroide_ll": "POINT(4.47920127 51.92272076)",
}


def load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text())


HOMES = load("rijnmond.json")
RULES = load("rijnmond_rules.json")
ADDRESSES = {
    edge["node"]["id"]: edge["node"].get("unit", {}).get("location", {}).get("addressLine1")
    for edge in HOMES["data"]["housingPublications"]["nodes"]["edges"]
}


def rijnmond(question: dict) -> dict:
    publication = question["variables"].get("publicationId")
    if not publication:
        return HOMES
    empty = {"publication": {"requirementMatchRules": NO_RULES, "priorityMatchRules": NO_RULES}}
    return RULES.get(ADDRESSES[publication], {"data": {"housingPublicationMatchRules": empty}})


def addresses(question: dict[str, list[str]]) -> tuple[dict, int]:
    """`storing` is Dutch for a breakdown, `niets` for nothing, and `traag` for slow."""
    text = question.get("q", [""])[0]
    if "traag" in text:
        time.sleep(3)
    if "storing" in text:
        return {}, 500
    return {"response": {"docs": [] if "niets" in text else [COOLSINGEL]}}, 200


class Stub(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        address = urlsplit(self.path)
        if address.path.startswith("/address/"):
            self._answer(*addresses(parse_qs(address.query)))
        else:
            self._answer(load("haaglanden.json"))

    def do_POST(self) -> None:
        self._answer(rijnmond(json.loads(self.rfile.read(int(self.headers["Content-Length"])))))

    def _answer(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


ThreadingHTTPServer(("0.0.0.0", 9000), Stub).serve_forever()
