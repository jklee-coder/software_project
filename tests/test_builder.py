from pathlib import Path
from unittest.mock import Mock, patch

from city_road_library.models import RoadRecord
from city_road_library.builder import build_city_library


def test_build_city_library_exports_files() -> None:
    records = [
        RoadRecord("雨花西路", "路", "雨花街道", "雨花台区", "南京市", "test", 118.7, 32.0)
    ]

    with patch("city_road_library.builder.OsmRoadClient"), patch(
        "city_road_library.builder.build_records_from_osm", Mock(return_value=records)
    ):
        result = build_city_library("南京市", 1, True, api_source="osm")

    assert result["count"] == 1
    assert result["records"][0]["road_name"] == "雨花西路"
    for file_path in result["files"].values():
        assert (Path.cwd() / file_path).exists()
