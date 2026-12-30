import pytest

from tests.e2e.conftest import App

pytestmark = pytest.mark.e2e


def test_dry_run_reads_both_sites(app: App):
    output = app.manage("check_sites", "--dry-run")
    assert "rijnmond: 9 homes" in output
    assert "Ganzenhoek 30, Spijkenisse (Nissewaard) | rent 937.23 | bedrooms 3" in output
    assert "haaglanden: 7 homes, 1 unreadable" in output
    assert "Sint Martinuslaan 280, Voorburg" in output
