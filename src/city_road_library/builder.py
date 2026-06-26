from __future__ import annotations

import csv
import time
from pathlib import Path

from .exporters import export_csv, export_excel, export_jieba_dict, export_json
from .models import RoadRecord
from .osm_client import OsmRoadClient, build_records_from_osm
from .amap_client import AmapRoadClient, build_records_from_amap
from .processor import deduplicate_records


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
RESOURCE_DIR = PROJECT_ROOT / "resources"


def build_city_library(
    city: str,
    limit: int,
    reverse_geocode: bool,
    offline_fallback: bool = False,
    country: str = "中国",
    api_source: str = "amap",
    amap_key: str = "",
) -> dict:
    """构建城市路名库。

    Parameters
    ----------
    api_source : str
        数据源："amap"（高德地图，默认）或 "osm"（OpenStreetMap）。
    amap_key : str
        高德地图 Web 服务 API Key，仅 api_source="amap" 时需要。
        也可通过环境变量 AMAP_KEY 设置。
    """
    if not city:
        raise ValueError("城市名称不能为空")
    if limit < 1 or limit > 500:
        raise ValueError("采集数量需要在 1 到 500 之间")

    mode = "online"
    network_error = ""
    source_label = "高德地图" if api_source == "amap" else "OpenStreetMap"

    try:
        if api_source == "amap":
            client = AmapRoadClient(api_key=amap_key) if amap_key else AmapRoadClient()
            records = build_records_from_amap(
                client=client,
                city=city,
                country=country,
                limit=limit,
                reverse_geocode=reverse_geocode,
            )
        else:
            client = OsmRoadClient()
            records = build_records_from_osm(
                client=client,
                city=city,
                country=country,
                limit=limit,
                reverse_geocode=reverse_geocode,
            )
    except Exception as exc:
        if not offline_fallback:
            raise RuntimeError(_network_error_message(exc, api_source)) from exc
        records = load_offline_records(city=city, limit=limit)
        mode = "offline"
        network_error = _network_error_message(exc, api_source)

    records = deduplicate_records(records)

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    safe_city = "".join(char for char in city if char.isalnum() or char in ("-", "_"))
    stamp = time.strftime("%Y%m%d_%H%M%S")
    base = f"{safe_city or 'city'}_{stamp}"

    files = {
        "csv": f"data/{base}_roads.csv",
        "json": f"data/{base}_roads.json",
        "excel": f"data/{base}_roads.xlsx",
        "dict": f"data/{base}_jieba_dict.txt",
    }

    export_csv(records, PROJECT_ROOT / files["csv"])
    export_json(records, PROJECT_ROOT / files["json"])
    export_excel(records, PROJECT_ROOT / files["excel"])
    export_jieba_dict(records, PROJECT_ROOT / files["dict"])

    return {
        "city": city,
        "count": len(records),
        "mode": mode,
        "network_error": network_error,
        "records": [record.to_dict() for record in records],
        "files": files,
    }


def resolve_project_path(relative_path: str) -> Path:
    return (PROJECT_ROOT / relative_path).resolve()


def load_offline_records(city: str, limit: int) -> list[RoadRecord]:
    cache = _find_latest_city_cache(city)
    if cache:
        return _read_records_csv(cache, limit)

    if "南京" in city:
        return _read_records_csv(RESOURCE_DIR / "offline_nanjing_roads.csv", limit)

    raise RuntimeError(
        f"当前网络无法访问公开地图接口，并且没有找到 {city} 的本地缓存数据。"
        "请先在能联网的电脑生成一次该城市数据，或使用南京市离线样例演示。"
    )


def _find_latest_city_cache(city: str) -> Path | None:
    if not DATA_DIR.exists():
        return None
    matches = sorted(
        DATA_DIR.glob(f"{city}_*_roads.csv"),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    return matches[0] if matches else None


def _read_records_csv(path: Path, limit: int) -> list[RoadRecord]:
    if not path.exists():
        raise FileNotFoundError(f"离线样例文件不存在：{path}")

    records: list[RoadRecord] = []
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        for row in reader:
            records.append(
                RoadRecord(
                    road_name=row.get("road_name", ""),
                    road_type=row.get("road_type", ""),
                    street_name=row.get("street_name", ""),
                    district_name=row.get("district_name", ""),
                    city_name=row.get("city_name", ""),
                    source=row.get("source", "OfflineSample"),
                    longitude=_to_float(row.get("longitude")),
                    latitude=_to_float(row.get("latitude")),
                )
            )
            if len(records) >= limit:
                break
    return records


def _to_float(value: str | None) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except ValueError:
        return None


def _network_error_message(exc: Exception, api_source: str = "osm") -> str:
    if api_source == "amap":
        return (
            "无法连接高德地图 API。\n\n"
            "可能原因：\n"
            "  1. API Key 未设置或无效 — 请在 https://lbs.amap.com 免费注册\n"
            "  2. 网络无法访问 restapi.amap.com\n"
            "  3. API 日调用量已用完（个人开发者每日 30 万次）\n\n"
            "解决方案：\n"
            "  A. 设置环境变量 AMAP_KEY=你的Key\n"
            "  B. CLI：添加 --amap-key 参数\n"
            "  C. 检查网络是否能 ping 通 restapi.amap.com\n"
            "  D. 切换回 OSM 数据源：--api osm\n"
            f"\n原始错误：{exc}"
        )
    return (
        "无法连接 OpenStreetMap 公开接口。\n\n"
        "可能原因：\n"
        "  1. 当前网络无法访问海外服务器\n"
        "  2. 防火墙/校园网/公司网限制了对 443 端口的 HTTPS 请求\n"
        "  3. 需要通过代理才能访问外网\n\n"
        "解决方案：\n"
        "  A. 切换到高德地图数据源（推荐）：--api amap\n"
        "  B. 在有网络的机器上生成数据，然后将整个项目（含 data/ 文件夹）\n"
        "     复制到目标机器，运行时开启离线模式\n"
        "  C. CLI：添加 --offline-fallback 参数\n"
        "     Web/桌面：勾选「离线模式」复选框\n"
        "  D. 如果使用代理：设置环境变量 HTTPS_PROXY 或 ROADLIB_PROXY\n"
        f"\n原始错误：{exc}"
    )
