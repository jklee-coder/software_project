from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Iterable

import pandas as pd

from .models import RoadRecord


CSV_COLUMNS = [
    "road_name",
    "road_type",
    "street_name",
    "district_name",
    "city_name",
    "source",
    "longitude",
    "latitude",
]


def export_csv(records: Iterable[RoadRecord], output_path: str | Path) -> None:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for record in records:
            writer.writerow(record.to_dict())


def export_json(records: Iterable[RoadRecord], output_path: str | Path) -> None:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = [record.to_dict() for record in records]
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def export_excel(records: Iterable[RoadRecord], output_path: str | Path) -> None:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    frame = pd.DataFrame([record.to_dict() for record in records], columns=CSV_COLUMNS)
    frame.to_excel(path, index=False)


def export_jieba_dict(records: Iterable[RoadRecord], output_path: str | Path, frequency: int = 100000) -> None:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    road_names = sorted({record.road_name for record in records})
    content = "\n".join(f"{name} {frequency} ns" for name in road_names)
    if content:
        content += "\n"
    path.write_text(content, encoding="utf-8")
