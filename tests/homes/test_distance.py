import pytest

from homes.distance import kilometres

WORK = (51.92272076, 4.47920127)
MATHENESSERDIJK = (51.91374023, 4.43329391)
GANZENHOEK = (51.84334913, 4.31420062)


def test_distance_between_known_points():
    assert kilometres(WORK, MATHENESSERDIJK) == pytest.approx(3.30, abs=0.02)
    assert kilometres(WORK, GANZENHOEK) == pytest.approx(14.36, abs=0.02)
    assert kilometres(WORK, WORK) == 0
