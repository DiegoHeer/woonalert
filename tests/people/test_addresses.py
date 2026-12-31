import httpx
import pytest
from loguru import logger

from people.addresses import Address, AddressError, find, search
from tests.conftest import COOLSINGEL, addresses_answer

FOUND = Address(COOLSINGEL["id"], "Coolsingel 40, 3011AD Rotterdam", 51.92272076, 4.47920127)


@pytest.fixture
def logged():
    lines = []
    sink = logger.add(lines.append, level="DEBUG")
    yield lambda: "".join(lines)
    logger.remove(sink)


def test_reads_an_address(addresses):
    assert search("coolsingel 40 rotterdam") == [FOUND]
    asked = addresses.asked[0]
    assert asked.path.endswith("/free")
    assert dict(asked.params) == {
        "q": "coolsingel 40 rotterdam",
        "fq": "type:(adres OR postcode OR weg)",
        "rows": "3",
        "fl": "id,weergavenaam,centroide_ll",
    }


def test_finds_an_address_again_by_its_id(addresses):
    assert find(FOUND.id) == FOUND
    assert addresses.asked[0].path.endswith("/lookup")
    assert addresses.asked[0].params["id"] == FOUND.id


def test_nothing_found(addresses):
    addresses.payload = addresses_answer()
    assert search("xqzzv") == []
    assert find("adr-gone") is None


def test_a_very_long_text_is_no_address(addresses):
    assert search("x" * 201) == []
    assert not addresses.asked


@pytest.mark.parametrize(("status", "payload"), [(500, {}), (200, {}), (200, []), (200, {"response": {"docs": [{}]}})])
def test_a_strange_answer_is_an_error(addresses, status, payload):
    addresses.status, addresses.payload = status, payload
    with pytest.raises(AddressError):
        search("coolsingel")


def test_no_answer_is_an_error(addresses):
    addresses.failure = httpx.ReadTimeout("too slow")
    with pytest.raises(AddressError):
        search("coolsingel")


def test_the_typed_address_is_never_logged(addresses, logged):
    addresses.status = 500
    with pytest.raises(AddressError) as error:
        search("Geheimstraat 1")
    assert "HTTPStatusError" in logged()
    assert "Geheimstraat" not in logged() + str(error.value)
    assert error.value.__suppress_context__
