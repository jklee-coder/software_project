from __future__ import annotations

import re
from collections.abc import Iterable

from .models import RoadRecord


ROAD_SUFFIXES = (
    "快速路",
    "高架路",
    "高速公路",
    "大道",
    "大街",
    "公路",
    "支路",
    "辅路",
    "环路",
    "隧道",
    "胡同",
    "弄",
    "巷",
    "街",
    "路",
    "道",
    "桥",
    "里",
    "坊",
)

SPLIT_PATTERN = re.compile(r"[;；、/|]")
SPACE_PATTERN = re.compile(r"\s+")
BRACKET_PATTERN = re.compile(r"[（(].*?[）)]")


def split_candidate_names(raw_name: str) -> list[str]:
    """Split aliases in an OSM name field into individual candidates."""
    if not raw_name:
        return []
    names = []
    for part in SPLIT_PATTERN.split(raw_name):
        cleaned = normalize_road_name(part)
        if cleaned:
            names.append(cleaned)
    return names


def normalize_road_name(name: str) -> str:
    name = name.strip()
    name = BRACKET_PATTERN.sub("", name)
    name = SPACE_PATTERN.sub("", name)
    name = name.strip("，,。.：:；;、-—_")
    return name


def detect_road_type(road_name: str) -> str:
    for suffix in ROAD_SUFFIXES:
        if road_name.endswith(suffix):
            return suffix
    return ""


def looks_like_road_name(road_name: str) -> bool:
    if len(road_name) < 2:
        return False
    if re.fullmatch(r"\d+", road_name):
        return False
    return bool(detect_road_type(road_name))


def deduplicate_records(records: Iterable[RoadRecord]) -> list[RoadRecord]:
    unique: dict[tuple[str, str, str, str], RoadRecord] = {}
    for record in records:
        key = (
            record.road_name,
            record.street_name,
            record.district_name,
            record.city_name,
        )
        if key not in unique:
            unique[key] = record
    return sorted(unique.values(), key=lambda item: (item.district_name, item.street_name, item.road_name))
