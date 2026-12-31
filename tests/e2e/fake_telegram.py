"""A small Telegram server. Tests push updates to it and read what the bot sent."""

import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl

updates: list[dict] = []
calls: list[dict] = []


def result(method: str, call: dict) -> object:
    if method == "getMe":
        return {"id": 1, "is_bot": True, "first_name": "Test", "username": "e2e_bot"}
    if method == "getUpdates":
        return waiting_updates(int(call.get("offset", 0)))
    if method in ("sendMessage", "editMessageText", "editMessageReplyMarkup"):
        calls.append(call)
        chat = {"id": int(call["chat_id"]), "type": "private"}
        return {"message_id": len(calls), "date": 0, "chat": chat, "text": "sent"}
    return True


def waiting_updates(offset: int) -> list[dict]:
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline:
        if found := [update for update in updates if update["update_id"] >= offset]:
            return found
        time.sleep(0.05)
    return []


class Telegram(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        self._answer(calls)

    def do_POST(self) -> None:
        body = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
        if self.path == "/test/update":
            updates.append(json.loads(body))
            self._answer({})
        else:
            self._answer({"ok": True, "result": result(self.path.rsplit("/", 1)[-1], dict(parse_qsl(body)))})

    def _answer(self, payload: object) -> None:
        body = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args: object) -> None:
        """Keep the test output short."""


ThreadingHTTPServer(("0.0.0.0", 9001), Telegram).serve_forever()
