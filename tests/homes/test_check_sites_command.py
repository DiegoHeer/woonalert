import httpx
import pytest
from django.core.management import CommandError, call_command

from homes.models import Home
from sites.registry import READERS
from tests.conftest import load

pytestmark = pytest.mark.django_db


@pytest.fixture
def site_answers(monkeypatch):
    answers = {"rijnmond": load("rijnmond.json"), "haaglanden": load("haaglanden.json")}

    def respond(request: httpx.Request) -> httpx.Response:
        site = "haaglanden" if "haaglanden" in request.url.host else "rijnmond"
        return httpx.Response(200, json=answers[site])

    for module in ("homes.management.commands.check_sites", "homes.checking"):
        monkeypatch.setattr(f"{module}.new_client", lambda: httpx.Client(transport=httpx.MockTransport(respond)))
    return answers


def test_dry_run_prints_homes_and_stores_nothing(site_answers, capsys):
    call_command("check_sites", "--dry-run")
    output = capsys.readouterr().out
    assert "Ganzenhoek 30" in output
    assert "Sint Martinuslaan 280" in output
    assert "rijnmond: 9 homes, 1 unreadable" in output
    assert Home.objects.count() == 0


def test_one_site_can_be_chosen(site_answers, capsys):
    call_command("check_sites", "--dry-run", "--site", "haaglanden")
    assert "Ganzenhoek 30" not in capsys.readouterr().out


def test_a_broken_site_does_not_stop_the_other(site_answers, capsys):
    site_answers["rijnmond"] = {"errors": [{"message": "nope"}]}
    with pytest.raises(CommandError, match="rijnmond"):
        call_command("check_sites", "--dry-run")
    assert "Sint Martinuslaan 280" in capsys.readouterr().out


def test_check_stores_homes_and_prints_the_result(site_answers, capsys):
    call_command("check_sites")
    assert "haaglanden: 7 homes, 1 unreadable" in capsys.readouterr().out
    assert Home.objects.filter(site="haaglanden").count() == 7


def test_failed_check_is_an_error_and_the_other_site_is_stored(site_answers):
    site_answers["rijnmond"] = {"errors": [{"message": "nope"}]}
    with pytest.raises(CommandError, match="rijnmond"):
        call_command("check_sites")
    assert Home.objects.filter(site="haaglanden").exists()


def test_crash_on_one_site_does_not_stop_the_other(site_answers, monkeypatch):
    monkeypatch.setattr(READERS["rijnmond"], "fetch", lambda _: 1 / 0)
    with pytest.raises(CommandError, match="rijnmond"):
        call_command("check_sites")
    assert Home.objects.filter(site="haaglanden").exists()
