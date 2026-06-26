from pathlib import Path

from city_road_library.builder import DATA_DIR
from city_road_library.web_app import _is_allowed_download


def test_allowed_download_stays_inside_data_dir() -> None:
    assert _is_allowed_download((DATA_DIR / "roads.csv").resolve())
    assert not _is_allowed_download(Path.cwd().resolve() / "README.md")
