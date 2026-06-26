import json

from city_road_library.exporters import export_csv, export_jieba_dict, export_json
from city_road_library.models import RoadRecord


def test_export_files(tmp_path) -> None:
    records = [
        RoadRecord("中山路", "路", "未知街道", "未知行政区", "南京市", "test", 118.1, 32.1)
    ]

    csv_path = tmp_path / "roads.csv"
    json_path = tmp_path / "roads.json"
    dict_path = tmp_path / "jieba.txt"

    export_csv(records, csv_path)
    export_json(records, json_path)
    export_jieba_dict(records, dict_path)

    assert "中山路" in csv_path.read_text(encoding="utf-8-sig")
    assert json.loads(json_path.read_text(encoding="utf-8"))[0]["road_name"] == "中山路"
    assert dict_path.read_text(encoding="utf-8") == "中山路 100000 ns\n"
