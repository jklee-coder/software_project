$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$env:PYTHONPATH = "src"
python -m city_road_library.cli serve --host "127.0.0.1" --port 8000
