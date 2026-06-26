from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any


@dataclass(frozen=True)
class RoadRecord:
    road_name: str
    road_type: str
    street_name: str
    district_name: str
    city_name: str
    source: str
    longitude: float | None = None
    latitude: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
