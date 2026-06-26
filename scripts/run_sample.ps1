$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$env:PYTHONPATH = "src"
$city = -join ((21335, 20140, 24066) | ForEach-Object { [char]$_ })
$demoText = -join ((25105, 20303, 22312, 21335, 20140, 24066, 20013, 23665, 21271, 36335, 38468, 36817, 65292, 26126, 22825, 21435, 21271, 20140, 19996, 36335, 12290) | ForEach-Object { [char]$_ })

$fetchArgs = @(
  "-m", "city_road_library.cli", "fetch",
  "--city", $city,
  "--limit", "30",
  "--reverse-geocode",
  "--csv", "data/roads.csv",
  "--json", "data/roads.json",
  "--excel", "data/roads.xlsx",
  "--dict", "data/jieba_road_dict.txt"
)
python @fetchArgs

$segmentArgs = @(
  "-m", "city_road_library.cli", "segment-demo",
  "--dict", "data/jieba_road_dict.txt",
  "--text", $demoText
)
python @segmentArgs
