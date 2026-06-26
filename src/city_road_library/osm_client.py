from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .models import RoadRecord
from .processor import detect_road_type, looks_like_road_name, split_candidate_names


NOMINATIM_URL = os.getenv("ROADLIB_NOMINATIM_URL", "https://nominatim.openstreetmap.org")
OVERPASS_URL = os.getenv("ROADLIB_OVERPASS_URL", "https://overpass-api.de/api/interpreter")
NOMINATIM_TIMEOUT = int(os.getenv("ROADLIB_NOMINATIM_TIMEOUT", "30"))
OVERPASS_TIMEOUT = int(os.getenv("ROADLIB_OVERPASS_TIMEOUT", "180"))
DEFAULT_PROXY = (
    os.getenv("ROADLIB_PROXY")
    or os.getenv("HTTPS_PROXY")
    or os.getenv("HTTP_PROXY")
    or None
)


@dataclass(frozen=True)
class OsmElement:
    element_id: int
    name: str
    longitude: float | None
    latitude: float | None
    tags: dict[str, Any]


class OsmRoadClient:
    def __init__(
        self,
        user_agent: str = "city-road-name-library/0.1 (student experiment)",
        request_timeout: int = OVERPASS_TIMEOUT,
        nominatim_timeout: int = NOMINATIM_TIMEOUT,
        proxy: str | None = DEFAULT_PROXY,
        verify_ssl: bool = True,
    ) -> None:
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": user_agent})

        # 代理配置
        if proxy:
            self.session.proxies = {"http": proxy, "https": proxy}

        # SSL 验证
        if not verify_ssl:
            self.session.verify = False
            import urllib3
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

        retry = Retry(
            total=4,
            connect=4,
            read=4,
            status=4,
            backoff_factor=1.2,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=("GET", "POST"),
        )
        adapter = HTTPAdapter(max_retries=retry)
        self.session.mount("https://", adapter)
        self.session.mount("http://", adapter)
        self.request_timeout = request_timeout
        self.nominatim_timeout = nominatim_timeout

    def check_connectivity(self, timeout: int = 8) -> dict[str, str]:
        """检测 Nominatim 和 Overpass API 的连通性，分阶段诊断。

        返回字典包含各服务的状态和诊断信息。"""
        results: dict[str, str] = {}

        # 记录代理状态
        proxy_url = self.session.proxies.get("https") if self.session.proxies else None
        results["proxy"] = proxy_url if proxy_url else "未配置"

        # --- Nominatim 诊断 ---
        nominatim_host = NOMINATIM_URL.replace("https://", "").replace("http://", "").rstrip("/")
        results["Nominatim"] = self._diagnose_endpoint(
            is_post=False,
            url=f"{NOMINATIM_URL}/search",
            params={"q": "南京市, 中国", "format": "jsonv2", "limit": 1},
            timeout=timeout,
        )

        # --- Overpass 诊断 ---
        results["Overpass"] = self._diagnose_endpoint(
            is_post=True,
            url=OVERPASS_URL,
            data={"data": "[out:json][timeout:5];node(0,0,0.1,0.1);out 1;"},
            timeout=timeout,
        )

        return results

    def _diagnose_endpoint(
        self,
        *,
        is_post: bool,
        url: str,
        params: dict | None = None,
        data: dict | None = None,
        timeout: int = 8,
    ) -> str:
        """分阶段诊断一个端点的连通性：DNS → TCP → TLS → HTTP。"""
        from urllib.parse import urlparse

        parsed = urlparse(url)
        host = parsed.hostname or ""
        port = parsed.port or (443 if parsed.scheme == "https" else 80)

        # 阶段 1: DNS 解析
        try:
            import socket
            ip_addr = socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM)
        except socket.gaierror:
            return f"[FAIL] DNS 解析失败：无法解析 {host}，请检查 DNS 设置或网络连接"
        except Exception as exc:
            return f"[FAIL] DNS 解析异常：{exc}"

        # 阶段 2: TCP 连接
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(min(timeout, 5))
            sock.connect((host, port))
            sock.close()
        except socket.timeout:
            return f"[FAIL] TCP 连接超时：{host}:{port} 不可达，可能需要代理或 VPN"
        except ConnectionRefusedError:
            return f"[FAIL] TCP 连接被拒绝：{host}:{port}"
        except OSError as exc:
            return f"[FAIL] TCP 连接失败 ({host}:{port})：{exc}"

        # 阶段 3 & 4: HTTPS + HTTP
        try:
            if is_post:
                response = self.session.post(url, data=data, timeout=timeout)
            else:
                response = self.session.get(url, params=params, timeout=timeout)
            response.raise_for_status()
            return "[OK] 可访问"
        except requests.exceptions.SSLError:
            return f"[FAIL] SSL 握手失败：{host}，证书验证不通过"
        except requests.exceptions.ConnectTimeout:
            return f"[FAIL] 连接超时：{host}:{port}（{timeout}秒），可能需要代理访问外网"
        except requests.exceptions.ReadTimeout:
            return f"[FAIL] 读取超时：{host} 已连接但响应过慢"
        except requests.exceptions.ConnectionError as exc:
            return f"[FAIL] 连接错误：{host} — {exc}"
        except requests.HTTPError as exc:
            return f"[WARN] HTTP 错误：{exc.response.status_code} {exc.response.reason}"
        except requests.RequestException as exc:
            return f"[FAIL] 请求失败：{exc}"

    def geocode_city(self, city: str, country: str = "中国") -> dict[str, Any]:
        response = self.session.get(
            f"{NOMINATIM_URL}/search",
            params={
                "q": f"{city}, {country}",
                "format": "jsonv2",
                "limit": 1,
                "addressdetails": 1,
            },
            timeout=self.nominatim_timeout,
        )
        response.raise_for_status()
        data = response.json()
        if not data:
            raise ValueError(f"没有找到城市：{city}")
        return data[0]

    def overpass_area_id(self, geocode_result: dict[str, Any]) -> int:
        osm_type = geocode_result.get("osm_type")
        osm_id = int(geocode_result["osm_id"])
        if osm_type == "relation":
            return 3_600_000_000 + osm_id
        if osm_type == "way":
            return 2_400_000_000 + osm_id
        raise ValueError(f"不支持的 OSM 区域类型：{osm_type}")

    def fetch_road_elements(self, city: str, country: str = "中国", limit: int | None = None) -> list[OsmElement]:
        city_result = self.geocode_city(city, country)
        area_id = self.overpass_area_id(city_result)
        query = f"""
        [out:json][timeout:{self.request_timeout}];
        area(id:{area_id})->.searchArea;
        (
          way["highway"]["name"](area.searchArea);
          relation["highway"]["name"](area.searchArea);
        );
        out tags center {limit if limit else ""};
        """
        response = self.session.post(
            OVERPASS_URL,
            data={"data": query},
            timeout=self.request_timeout + 30,
        )
        response.raise_for_status()
        elements = []
        for item in response.json().get("elements", []):
            tags = item.get("tags", {})
            name = tags.get("name:zh") or tags.get("name")
            if not name:
                continue
            center = item.get("center", {})
            elements.append(
                OsmElement(
                    element_id=int(item["id"]),
                    name=name,
                    longitude=center.get("lon"),
                    latitude=center.get("lat"),
                    tags=tags,
                )
            )
        return elements

    def reverse_address(self, longitude: float, latitude: float) -> dict[str, str]:
        response = self.session.get(
            f"{NOMINATIM_URL}/reverse",
            params={
                "format": "jsonv2",
                "lon": longitude,
                "lat": latitude,
                "zoom": 18,
                "addressdetails": 1,
            },
            timeout=self.nominatim_timeout,
        )
        response.raise_for_status()
        time.sleep(1.05)
        return response.json().get("address", {})


def build_records_from_osm(
    client: OsmRoadClient,
    city: str,
    country: str = "中国",
    limit: int | None = None,
    reverse_geocode: bool = False,
) -> list[RoadRecord]:
    records: list[RoadRecord] = []
    for element in client.fetch_road_elements(city=city, country=country, limit=limit):
        base_district = _district_from_tags(element.tags)
        base_street = _street_from_tags(element.tags)

        if reverse_geocode and element.longitude is not None and element.latitude is not None:
            try:
                address = client.reverse_address(element.longitude, element.latitude)
            except requests.RequestException:
                address = {}
            base_district = _district_from_address(address) or base_district
            base_street = _street_from_address(address) or base_street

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
                    source="OpenStreetMap",
                    longitude=element.longitude,
                    latitude=element.latitude,
                )
            )
    return records


def _district_from_tags(tags: dict[str, Any]) -> str:
    return str(
        tags.get("addr:district")
        or tags.get("district")
        or tags.get("is_in:district")
        or ""
    )


def _street_from_tags(tags: dict[str, Any]) -> str:
    return str(
        tags.get("addr:suburb")
        or tags.get("addr:street")
        or tags.get("suburb")
        or tags.get("town")
        or tags.get("village")
        or ""
    )


def _district_from_address(address: dict[str, str]) -> str:
    city = address.get("city", "")
    if city.endswith(("区", "县", "旗")):
        return city
    return (
        address.get("city_district")
        or address.get("district")
        or address.get("county")
        or address.get("borough")
        or ""
    )


def _street_from_address(address: dict[str, str]) -> str:
    return (
        address.get("suburb")
        or address.get("quarter")
        or address.get("neighbourhood")
        or address.get("town")
        or address.get("village")
        or address.get("municipality")
        or ""
    )
