$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$env:PYTHONPATH = "src"
python -m city_road_library.cli desktop
