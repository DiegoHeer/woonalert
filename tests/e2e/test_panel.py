import re
from html import unescape

import pytest

from tests.e2e.conftest import App, Browser, Chat, wait_until

pytestmark = pytest.mark.e2e

JOINED = """
from people.models import Person
print(Person.objects.create(name='Panel', chat_id=7002, setup_done=True, municipalities=['Rotterdam'], people=1).pk)
"""


def test_admin_signs_in_changes_a_person_and_checks_a_site(app: App):
    person, chat, browser = app.shell(JOINED), Chat(7002), Browser()
    start_page = browser.sign_in("admin@example.com")
    assert start_page.url.path == "/" and "sent today</h1>" in start_page.text
    style = re.search(r'href="(/static/panel/[^"]+)"', start_page.text)
    icon = re.search(r'<link rel="icon"\s+href="([^"]+)"', start_page.text)
    assert browser.get(style[1]).status_code == browser.get(icon[1]).status_code == 200

    preferences = {"municipalities": ["Rotterdam"], "min_bedrooms": "0", "people": "1", "children": "0"}
    page = browser.submit(f"/people/{person}/", name="Panel", language="en", max_rent="1264", **preferences)
    assert "got a message" in page.text
    assert "Highest rent: €1,264" in chat.received()[0]

    page = browser.submit("/check/rijnmond/")
    assert re.search(r"Woonnet Rijnmond works: \d+ homes", page.text)
    assert wait_until(lambda: any("Mathenesserdijk 9" in text for text in chat.received()), seconds=15)
    links = re.findall(r'href="(/homes/\?person=[^"]+)"', browser.get("/").text)
    assert "Mathenesserdijk 9" in browser.get(unescape(links[0])).text
    found = browser.get("/homes/?q=mathenesserdijk+rotterdam").text
    assert "Mathenesserdijk 9" in found and "Sent " in found and "1 home, 1 online" in found
    assert browser.get("/old/").status_code == 404

    assert "You are logged out" in browser.submit("/logout/").text


def test_other_account_is_refused(app: App):
    browser = Browser()
    assert browser.sign_in("stranger@example.com").status_code == 403
    assert browser.get("/").url.port == 18002  # the login server again
