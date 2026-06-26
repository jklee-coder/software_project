from __future__ import annotations

import argparse
import os
from pathlib import Path

from .builder import build_city_library
from .osm_client import OsmRoadClient
from .amap_client import AmapRoadClient


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="建立城市地址路名库")
    subparsers = parser.add_subparsers(dest="command", required=True)

    fetch = subparsers.add_parser("fetch", help="从地图数据采集城市道路名称")
    fetch.add_argument("--city", required=True, help="城市名称，例如：杭州市、南京市、上海市")
    fetch.add_argument("--country", default="中国", help="国家或地区，默认：中国")
    fetch.add_argument("--limit", type=int, default=None, help="最多采集的道路元素数量")
    fetch.add_argument("--api", choices=["amap", "osm"], default="amap",
                       help="数据源：amap=高德地图（默认），osm=OpenStreetMap")
    fetch.add_argument("--amap-key", default="", help="高德地图 Web 服务 API Key（也可设环境变量 AMAP_KEY）")
    fetch.add_argument("--reverse-geocode", action="store_true", help="使用反向地理编码补充行政区/街道，速度较慢")
    fetch.add_argument("--offline-fallback", action="store_true", help="联网失败时使用本地缓存或南京市离线样例")
    fetch.add_argument("--connectivity-check", action="store_true", help="在采集前先检测网络连通性")

    connectivity_parser = subparsers.add_parser("connectivity", help="检测地图 API 的连通性")
    connectivity_parser.add_argument("--api", choices=["amap", "osm"], default="amap",
                                     help="要检测的数据源（默认 amap）")

    segment = subparsers.add_parser("segment-demo", help="加载路名词典并演示中文分词")
    segment.add_argument("--dict", default="data/jieba_road_dict.txt", help="jieba 自定义词典路径")
    segment.add_argument("--text", required=True, help="待分词文本")

    serve = subparsers.add_parser("serve", help="启动本地网页界面")
    serve.add_argument("--host", default="127.0.0.1", help="监听地址")
    serve.add_argument("--port", type=int, default=8000, help="监听端口")

    subparsers.add_parser("desktop", help="启动桌面程序界面")
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "connectivity":
        if getattr(args, "api", "amap") == "amap":
            amap_key_val = os.environ.get("AMAP_KEY", "")
            client = AmapRoadClient(api_key=amap_key_val) if amap_key_val else AmapRoadClient()
            print("正在检测高德地图 API 连通性...\n")
            results = client.check_connectivity()
            print(f"代理状态：{results.get('proxy', '未知')}")
            print(f"高德地图：{results.get('Amap', '未知')}")
        else:
            client = OsmRoadClient()
            print("正在检测 OpenStreetMap API 连通性...\n")
            results = client.check_connectivity()
            print(f"代理状态：{results.get('proxy', '未知')}")
            print(f"Nominatim 地理编码：{results.get('Nominatim', '未知')}")
            print(f"Overpass 查询：{results.get('Overpass', '未知')}")
        return

    if args.command == "fetch":
        # 可选的连通性预检
        if args.connectivity_check:
            print("正在检测网络连通性...\n")
            api_choice = getattr(args, "api", "amap")
            if api_choice == "amap":
                amap_key_val = args.amap_key or os.environ.get("AMAP_KEY", "")
                client = AmapRoadClient(api_key=amap_key_val) if amap_key_val else AmapRoadClient()
                results = client.check_connectivity()
                print(f"代理状态：{results.get('proxy', '未知')}")
                print(f"高德地图：{results.get('Amap', '未知')}")
            else:
                client = OsmRoadClient()
                results = client.check_connectivity()
                print(f"代理状态：{results.get('proxy', '未知')}")
                print(f"Nominatim：{results.get('Nominatim', '未知')}")
                print(f"Overpass：{results.get('Overpass', '未知')}")
            print()

        result = build_city_library(
            city=args.city,
            limit=args.limit or 500,
            reverse_geocode=args.reverse_geocode,
            offline_fallback=args.offline_fallback,
            country=args.country,
            api_source=getattr(args, "api", "amap"),
            amap_key=args.amap_key,
        )

        mode_label = "离线模式（使用本地缓存）" if result["mode"] == "offline" else "联网模式"
        print(f"模式：{mode_label}")
        print(f"城市：{result['city']}")
        print(f"道路记录数：{result['count']}")
        for key, path in result["files"].items():
            print(f"{key}: {Path(path).resolve()}")
        if result.get("network_error"):
            print(f"\n⚠ 网络错误（已使用离线数据）：{result['network_error']}")
    elif args.command == "segment-demo":
        import jieba

        dict_path = Path(args.dict)
        if not dict_path.exists():
            raise FileNotFoundError(f"词典文件不存在：{dict_path}")
        jieba.load_userdict(str(dict_path))
        print("/".join(jieba.cut(args.text)))
    elif args.command == "serve":
        from .web_app import run_server

        run_server(host=args.host, port=args.port)
    elif args.command == "desktop":
        from .desktop_app import main as run_desktop

        run_desktop()


if __name__ == "__main__":
    main()
