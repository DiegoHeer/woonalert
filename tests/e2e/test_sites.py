import pytest

from tests.e2e.conftest import App

pytestmark = pytest.mark.e2e


def test_dry_run_reads_both_sites(app: App):
    output = app.manage("check_sites", "--dry-run")
    assert "rijnmond: 9 homes" in output
    assert "Ganzenhoek 30, Spijkenisse (Nissewaard) | rent 937.23 | bedrooms 3" in output
    assert "haaglanden: 7 homes, 1 unreadable" in output
    assert "Sint Martinuslaan 280, Voorburg" in output


def test_check_stores_fits_and_hidden_reasons(app: App):
    app.shell(
        "from people.models import Person; from sites.registry import READERS; "
        "Person.objects.create(name='Test', chat_id=1, setup_done=True, income=45000, birth_year=1990, max_rent=1263, "
        "municipalities=[town for reader in READERS.values() for town in reader.municipalities])"
    )
    app.manage("check_sites")
    assert app.shell(match_of("Mathenesserdijk 9")) == "True [] ['unknown_group']"
    assert app.shell(match_of("Rijnsingel 437")) == (
        "False ['people'] ['lower_chance', 'lower_chance', 'lower_chance', 'priority_for']"
    )


def match_of(address: str) -> str:
    return (
        f"from homes.models import Match; match = Match.objects.get(person__chat_id=1, home__address={address!r}); "
        "print(match.fits, *([note['code'] for note in notes] for notes in (match.reasons, match.warnings)))"
    )
