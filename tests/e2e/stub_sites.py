"""Serves the saved site answers, so end-to-end tests never touch the real sites."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

FIXTURES = Path("/fixtures")
NO_RULES = {"name": None, "and": None, "or": None}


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


class Stub(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        self._answer(load("haaglanden.json"))

    def do_POST(self) -> None:
        self._answer(rijnmond(json.loads(self.rfile.read(int(self.headers["Content-Length"])))))

    def _answer(self, payload: dict) -> None:
        body = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


ThreadingHTTPServer(("0.0.0.0", 9000), Stub).serve_forever()
