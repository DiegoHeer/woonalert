import pytest

from homes.rules import PlaceLimit
from tests.bot.conftest import add_person, add_place

pytestmark = pytest.mark.django_db


def test_only_places_with_a_limit_count_and_keep_their_number():
    person = add_person()
    add_place(person)
    add_place(person, "school")
    add_place(person, "school", limit=5)
    assert person.preferences().places == (PlaceLimit("school", 2, (51.92272076, 4.47920127), 5),)
