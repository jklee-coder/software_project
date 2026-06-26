@echo off
cd /d "%~dp0"
set PYTHONPATH=src
where pythonw >nul 2>nul
if %ERRORLEVEL%==0 (
  start "" pythonw -m city_road_library.cli desktop
) else (
  python -m city_road_library.cli desktop
)
