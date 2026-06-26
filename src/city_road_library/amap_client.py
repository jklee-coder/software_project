from __future__ import annotations

import os
import time
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .models import RoadRecord
from .osm_client import OsmElement
from .processor import detect_road_type, looks_like_road_name, split_candidate_names


AMAP_BASE_URL = "https://restapi.amap.com/v3"
AMAP_KEY = os.getenv("AMAP_KEY", "42480d506fb92f6443fa2f3bc46fe5c0")

# 路名后缀关键词 — 用于 POI 文本搜索
ROAD_KEYWORDS = "路|街|大道|巷|胡同|弄|公路|支路|环路|大街|南路|北路|东路|西路|中路|横路|直街"


class AmapRoadClient:
    """高德地图 Web API 客户端。

    通过高德 POI 搜索和逆地理编码获取城市道路数据，
    替代 OpenStreetMap Nominatim + Overpass API。

    需要高德 Web 服务 API Key（在 https://lbs.amap.com 免费申请）。
    """

    def __init__(
        self,
        api_key: str = AMAP_KEY,
        user_agent: str = "city-road-name-library/0.1 (student experiment)",
        proxy: str | None = None,
        verify_ssl: bool = True,
    ) -> None:
        if not api_key:
            raise ValueError(
                "高德地图 API Key 未设置。\n"
                "请设置环境变量 AMAP_KEY，或在命令行传入 --amap-key 参数。"
            )

        self.api_key = api_key
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": user_agent})

        if proxy:
            self.session.proxies = {"http": proxy, "https": proxy}

        if not verify_ssl:
            self.session.verify = False
            import urllib3
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

        retry = Retry(
            total=3,
            connect=3,
            read=3,
            status=3,
            backoff_factor=0.8,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=("GET", "POST"),
        )
        adapter = HTTPAdapter(max_retries=retry)
        self.session.mount("https://", adapter)
        self.session.mount("http://", adapter)

    # ------------------------------------------------------------------
    # 连通性检测
    # ------------------------------------------------------------------

    def check_connectivity(self, timeout: int = 8) -> dict[str, str]:
        """检测高德 API 连通性。"""
        results: dict[str, str] = {}
        proxy_url = self.session.proxies.get("https") if self.session.proxies else None
        results["proxy"] = proxy_url if proxy_url else "未配置"

        results["Amap"] = self._diagnose_amap(timeout)
        return results

    def _diagnose_amap(self, timeout: int = 8) -> str:
        """分阶段诊断高德 API 连通性。"""
        from urllib.parse import urlparse

        parsed = urlparse(AMAP_BASE_URL)
        host = parsed.hostname or ""
        port = parsed.port or 443

        # DNS
        try:
            import socket
            socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM)
        except socket.gaierror:
            return f"[FAIL] DNS 解析失败：无法解析 {host}"
        except Exception as exc:
            return f"[FAIL] DNS 解析异常：{exc}"

        # TCP
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(min(timeout, 5))
            sock.connect((host, port))
            sock.close()
        except socket.timeout:
            return f"[FAIL] TCP 连接超时：{host}:{port} 不可达"
        except OSError as exc:
            return f"[FAIL] TCP 连接失败 ({host}:{port})：{exc}"

        # API 请求
        try:
            response = self.session.get(
                f"{AMAP_BASE_URL}/config/district",
                params={"keywords": "中国", "subdistrict": 0, "key": self.api_key},
                timeout=timeout,
            )
            data = response.json()
            if data.get("status") == "1":
                return "[OK] 可访问，API Key 有效"
            return f"[WARN] API 返回错误：{data.get('info', '未知错误')}"
        except requests.exceptions.ConnectTimeout:
            return f"[FAIL] 连接超时：{host}:{port}"
        except requests.RequestException as exc:
            return f"[FAIL] 请求失败：{exc}"

    # ------------------------------------------------------------------
    # 城市 adcode 获取
    # ------------------------------------------------------------------

    def _get_city_adcode(self, city: str) -> str:
        """通过行政区域查询获取城市 adcode。

        例如：南京市 → "320100"
        """
        response = self.session.get(
            f"{AMAP_BASE_URL}/config/district",
            params={
                "keywords": city,
                "subdistrict": 0,
                "key": self.api_key,
            },
            timeout=15,
        )
        response.raise_for_status()
        data = response.json()
        if data.get("status") != "1":
            raise RuntimeError(f"高德行政区域查询失败：{data.get('info', '未知错误')}")

        districts = data.get("districts", [])
        if not districts:
            raise ValueError(f"没有找到城市：{city}")

        adcode = districts[0].get("adcode", "")
        if not adcode:
            raise ValueError(f"无法获取城市 {city} 的 adcode")

        return adcode

    # ------------------------------------------------------------------
    # 道路元素采集
    # ------------------------------------------------------------------

    def fetch_road_elements(
        self, city: str, country: str = "中国", limit: int | None = None
    ) -> list[OsmElement]:
        """通过高德 POI 文本搜索采集城市道路元素。

        策略：用路名后缀关键词 + types=190300（道路名分类）分页搜索。
        """
        adcode = self._get_city_adcode(city)

        effective_limit = limit or 200
        per_page = 25  # 高德 text 搜索最大 offset
        max_pages = min(45, (effective_limit + per_page - 1) // per_page + 5)

        elements: list[OsmElement] = []
        seen_names: set[str] = set()

        for page in range(1, max_pages + 1):
            if len(elements) >= effective_limit:
                break

            try:
                response = self.session.get(
                    f"{AMAP_BASE_URL}/place/text",
                    params={
                        "keywords": ROAD_KEYWORDS,
                        "types": "190300",  # 地名地址信息·道路名
                        "city": adcode,
                        "citylimit": "true",
                        "offset": per_page,
                        "page": page,
                        "extensions": "all",
                        "key": self.api_key,
                    },
                    timeout=20,
                )
                response.raise_for_status()
                data = response.json()
            except requests.RequestException as exc:
                # 单页失败不中断，继续下一页
                print(f"[高德] 第 {page} 页请求失败：{exc}")
                continue

            if data.get("status") != "1":
                # 可能已无更多数据
                break

            pois = data.get("pois", [])
            if not pois:
                break

            for poi in pois:
                name = poi.get("name", "").strip()
                if not name or name in seen_names:
                    continue
                # 必须看起来像路名
                if not looks_like_road_name(name):
                    continue

                seen_names.add(name)
                location = poi.get("location", "")
                lng, lat = None, None
                if location and "," in location:
                    try:
                        parts = location.split(",")
                        lng = float(parts[0])
                        lat = float(parts[1])
                    except (ValueError, IndexError):
                        pass

                elements.append(
                    OsmElement(
                        element_id=_safe_element_id(poi.get("id", ""), len(elements)),
                        name=name,
                        longitude=lng,
                        latitude=lat,
                        tags={
                            "adname": poi.get("adname", ""),
                            "address": poi.get("address", ""),
                            "cityname": poi.get("cityname", ""),
                            "pname": poi.get("pname", ""),
                            "type": poi.get("type", ""),
                            "business_area": poi.get("business_area", ""),
                        },
                    )
                )

                if len(elements) >= effective_limit:
                    break

            # 分页间隔 — 高德 QPS 限制为 30/s，保守间隔
            time.sleep(0.3)

        return elements

    # ------------------------------------------------------------------
    # 逆地理编码
    # ------------------------------------------------------------------

    def reverse_address(self, longitude: float, latitude: float) -> dict[str, str]:
        """高德逆地理编码。

        返回的 address dict 需要兼容 _district_from_address / _street_from_address
        中读取的字段名。
        """
        location = f"{longitude},{latitude}"
        response = self.session.get(
            f"{AMAP_BASE_URL}/geocode/regeo",
            params={
                "location": location,
                "extensions": "all",
                "key": self.api_key,
            },
            timeout=15,
        )
        response.raise_for_status()
        data = response.json()

        if data.get("status") != "1":
            return {}

        regeo = data.get("regeocode", {})
        component = regeo.get("addressComponent", {})

        # 将高德的字段映射到 OSM 风格的 address dict
        # 这样现有的 _district_from_address() 和 _street_from_address() 可以直接使用
        address: dict[str, str] = {}

        # 区县
        district = component.get("district", "")
        if isinstance(district, str) and district:
            address["district"] = district
            address["city_district"] = district
            # 如果 district 以 区/县/旗 结尾，也放到 city 字段
            if district.endswith(("区", "县", "旗")):
                address["city"] = district

        # 街道/乡镇
        township = component.get("township", "")
        if isinstance(township, str) and township:
            address["suburb"] = township
            address["town"] = township

        # 社区/小区
        neighborhood = component.get("neighborhood", {})
        if isinstance(neighborhood, dict):
            nb_name = neighborhood.get("name", "")
            if nb_name:
                address["neighbourhood"] = nb_name
                address["quarter"] = nb_name

        # 街道门牌
        street_number = component.get("streetNumber", {})
        if isinstance(street_number, dict):
            street = street_number.get("street", "")
            if street:
                address["street"] = street

        # building
        building = component.get("building", {})
        if isinstance(building, dict):
            bld_name = building.get("name", "")
            if bld_name:
                address["building"] = bld_name

        return address


# ------------------------------------------------------------------
# 从高德元素构建 RoadRecord（与 OSM 版本并行）
# ------------------------------------------------------------------

def _safe_element_id(raw_id: str, fallback_index: int) -> int:
    """将高德 POI ID 安全转为整数。

    高德返回的 ID 格式不统一（如 "B02300Z01"、"ZAPQE005Q"），
    无法直接 int() 时使用 hash 或 fallback。
    """
    if not raw_id:
        return fallback_index
    # 去掉常见前缀
    cleaned = raw_id.lstrip("B0")
    try:
        return int(cleaned)
    except ValueError:
        # 非数字 ID，用 hash 生成唯一整数
        return abs(hash(raw_id)) % (10 ** 9)


def build_records_from_amap(
    client: AmapRoadClient,
    city: str,
    country: str = "中国",
    limit: int | None = None,
    reverse_geocode: bool = False,
) -> list[RoadRecord]:
    """从高德地图 POI 数据构建 RoadRecord 列表。

    与 build_records_from_osm() 的接口完全一致，方便在 builder 中切换。
    """
    records: list[RoadRecord] = []
    elements = client.fetch_road_elements(city=city, country=country, limit=limit)

    for element in elements:
        tags = element.tags

        # 从 POI 属性中提取行政区（高德直接提供了 adname 区县名）
        base_district = _district_from_amap(tags)
        base_street = _street_from_amap(tags)

        # 可选：逆地理编码补充
        if reverse_geocode and element.longitude is not None and element.latitude is not None:
            try:
                address = client.reverse_address(element.longitude, element.latitude)
            except requests.RequestException:
                address = {}
            base_district = _district_from_amap_reverse(address) or base_district
            base_street = _street_from_amap_reverse(address) or base_street

        for road_name in split_candidate_names(element.name):
            if not looks_like_road_name(road_name):
                continue
            records.append(
                RoadRecord(
                    road_name=road_name,
                    road_type=detect_road_type(road_name),
                    street_name=base_street or "未知街道",
                    district_name=base_district or "未知行政区",
                    city_name=city,
                    source="高德地图",
                    longitude=element.longitude,
                    latitude=element.latitude,
                )
            )

    return records


def _district_from_amap(tags: dict[str, Any]) -> str:
    """从高德 POI 属性中提取行政区名称。"""
    return str(tags.get("adname") or tags.get("district") or "")


def _street_from_amap(tags: dict[str, Any]) -> str:
    """从高德 POI 属性中提取街道/乡镇信息。"""
    # 高德 POI address 格式通常包含街道信息
    address = tags.get("address", "")
    business_area = tags.get("business_area", "")

    # 尝试从 address 中提取（高德 address 如 "玄武区中山路18号"）
    for part in [address, business_area]:
        if part:
            # 简单返回第一个看起来像街道的部分
            return str(part)
    return ""


def _district_from_amap_reverse(address: dict[str, str]) -> str:
    """从高德逆地理编码结果中提取行政区。"""
    return address.get("district") or address.get("city_district") or address.get("city") or ""


def _street_from_amap_reverse(address: dict[str, str]) -> str:
    """从高德逆地理编码结果中提取街道信息。"""
    return (
        address.get("street")
        or address.get("suburb")
        or address.get("town")
        or address.get("neighbourhood")
        or address.get("quarter")
        or ""
    )
