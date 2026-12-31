import pytest
from django.contrib.auth.models import User
from django.utils import timezone

from homes.models import SiteCheck
from tests.bot.conftest import add_match, add_person

pytestmark = pytest.mark.django_db


@pytest.fixture
def panel(client):
    client.force_login(User.objects.create_superuser("admin"))
    return client


@pytest.mark.parametrize("model", ["home", "match", "sitecheck"])
def test_homes_matches_and_checks_are_read_only(panel, add_home, model):
    match = add_match(add_person(), add_home(), sent_at=timezone.now())
    check = SiteCheck.objects.create(site="rijnmond", ok=True, finished_at=timezone.now())
    row = {"home": match.home, "match": match, "sitecheck": check}[model]
    assert panel.get(f"/old/homes/{model}/").status_code == 200
    page = f"/old/homes/{model}/{row.pk}/"
    assert panel.get(page + "change/").status_code == 200
    assert panel.post(page + "change/", {}).status_code == 403
    assert panel.post(page + "delete/", {"post": "yes"}).status_code == 403
    assert panel.get(f"/old/homes/{model}/add/").status_code == 403
