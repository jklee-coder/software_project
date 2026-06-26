from city_road_library.models import RoadRecord
from city_road_library.processor import (
    deduplicate_records,
    detect_road_type,
    looks_like_road_name,
    normalize_road_name,
    split_candidate_names,
)


def test_normalize_road_name_removes_spaces_and_brackets() -> None:
    assert normalize_road_name(" 中 山 路（东段） ") == "中山路"


def test_split_candidate_names() -> None:
    assert split_candidate_names("人民路;建设巷、解放大道") == ["人民路", "建设巷", "解放大道"]


def test_detect_road_type_prefers_long_suffix() -> None:
    assert detect_road_type("人民大道") == "大道"
    assert detect_road_type("中山路") == "路"


def test_looks_like_road_name() -> None:
    assert looks_like_road_name("中山路")
    assert not looks_like_road_name("中山公园")


def test_deduplicate_records() -> None:
    records = [
        RoadRecord("中山路", "路", "南湖街道", "玄武区", "南京市", "test"),
        RoadRecord("中山路", "路", "南湖街道", "玄武区", "南京市", "test"),
    ]
    assert len(deduplicate_records(records)) == 1
