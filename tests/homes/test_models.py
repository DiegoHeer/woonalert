import pytest

from homes.models import Home
from sites.rijnmond import Rijnmond
from tests.conftest import load

pytestmark = pytest.mark.django_db


def test_home_keeps_everything_the_reader_found(client_for):
    reader = Rijnmond()
    found = next(home for home in reader.fetch(client_for(load("rijnmond.json"))) if home.address == "Viskaarweg 132")
    found = reader.with_rules(client_for(load("rijnmond_rules.json")["Viskaarweg 132"]), found)
    Home.objects.create(**Home.values_from(found))
    assert Home.objects.get().to_data() == found
