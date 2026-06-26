from city_road_library.osm_client import _district_from_address, _street_from_address


def test_district_from_address_uses_city_when_city_is_district() -> None:
    address = {"city": "雨花台区", "suburb": "雨花街道", "state": "江苏省"}

    assert _district_from_address(address) == "雨花台区"
    assert _street_from_address(address) == "雨花街道"
