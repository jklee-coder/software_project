# 城市地址路名库实验

本项目实现“建立城市地址路名库”实验课题：从公开地图数据采集某城市道路名称，清洗、去重并导出为结构化文件，同时生成可用于中文分词的 `jieba` 自定义词典。

## 功能

- 支持**高德地图**（默认）和 OpenStreetMap 两种数据源
- 通过地图 POI 搜索 + 逆地理编码采集城市道路数据
- 提取包含”路、街、巷、大道、公路、胡同、弄”等后缀的道路名
- 对道路名进行去空格、去括号说明、拆分别名、去重处理
- 输出 CSV、JSON、Excel 三种结构化文件
- 输出 `jieba` 自定义词典文件
- 加载生成的词典进行中文分词演示
- 可选使用反向地理编码补充所属行政区和街道

## 环境要求

- PC：4 核 CPU、8GB 内存、50GB 硬盘
- Python 3.9+
- 可连接互联网
- **高德地图 Web 服务 API Key**（免费注册：https://lbs.amap.com ，个人开发者每日 30 万次调用）

## 安装依赖

```powershell
pip install -r requirements.txt
```

## 获取高德 API Key

1. 访问 https://lbs.amap.com 注册账号
2. 进入「应用管理 → 我的应用」创建应用
3. 添加 Key，「服务平台」选择 **Web 服务**
4. 将获取的 Key 设置为环境变量：

```powershell
$env:AMAP_KEY = "你的Key"
```

或通过命令行参数传入：`--amap-key 你的Key`

## 运行示例

启动桌面程序：

```powershell
.\run_desktop.bat
```

或使用 PowerShell：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run_desktop.ps1
```

桌面程序中可以输入城市、设置采集数量、勾选“补全街道/行政区”，点击“生成路名库”后会在窗口表格中显示结果，并在 `data` 目录生成 CSV、Excel、JSON 和 `jieba` 词典文件。

启动图形化网页界面：

```powershell
$env:PYTHONPATH="src"
python -m city_road_library.cli serve --port 8000
```

然后在浏览器打开：

```text
http://127.0.0.1:8000
```

网页中输入城市名称，点击“生成路名库”，后台会联网采集道路数据并生成 CSV、Excel、JSON 和 `jieba` 词典下载文件。

### 使用高德地图（默认，推荐）

采集南京市前 200 条道路元素：

```powershell
$env:PYTHONPATH=”src”
$env:AMAP_KEY = “你的Key”
python -m city_road_library.cli fetch --city “南京市” --limit 200
```

启用反向地理编码补充街道/行政区：

```powershell
$env:PYTHONPATH=”src”
$env:AMAP_KEY = “你的Key”
python -m city_road_library.cli fetch --city “南京市” --limit 50 --reverse-geocode
```

### 使用 OpenStreetMap（备选）

```powershell
$env:PYTHONPATH=”src”
python -m city_road_library.cli fetch --city “南京市” --limit 200 --api osm
```

也可以直接运行样例脚本。脚本会启用反向地理编码，尽量补全”所属街道、所属行政区”：

```powershell
.\scripts\run_sample.ps1
```

输出文件默认保存在 `data` 目录：

- `data/{城市名}_{时间戳}_roads.csv`
- `data/{城市名}_{时间戳}_roads.json`
- `data/{城市名}_{时间戳}_roads.xlsx`
- `data/{城市名}_{时间戳}_jieba_dict.txt

## 输出字段

| 字段 | 含义 |
| --- | --- |
| road_name | 道路名称 |
| road_type | 道路后缀类型 |
| street_name | 所属街道，无法识别时为“未知街道” |
| district_name | 所属行政区，无法识别时为“未知行政区” |
| city_name | 所在城市 |
| source | 数据来源 |
| longitude | 经度 |
| latitude | 纬度 |

## jieba 词典使用示例

`jieba` 词典文件不是表格，而是分词工具要求的格式：

```text
雨花西路 100000 ns
```

其中 `雨花西路` 是词条，`100000` 是词频，`ns` 表示地名词性。真正的实验表格数据请查看 `roads.csv`、`roads.xlsx` 或 `roads.json`。

```python
import jieba

jieba.load_userdict("data/jieba_road_dict.txt")
print(list(jieba.cut("我住在南京市中山路附近")))
```

命令行演示：

```powershell
$env:PYTHONPATH="src"
python -m city_road_library.cli segment-demo --dict "data/jieba_road_dict.txt" --text "我住在南京市中山北路附近"
```

## 测试

```powershell
$env:PYTHONPATH="src"
pytest
```

## 实验流程

1. 确定目标城市。
2. 使用公开地图 API 获取城市范围内的道路元素。
3. 提取道路名称并按后缀筛选。
4. 清洗道路名，拆分别名并去重。
5. 导出道路名称、所属街道、所属行政区、所在城市等字段。
6. 生成 NLP 分词词典。
7. 使用单元测试和采集样例验证结果。

## 网络配置与离线使用

### 环境变量

| 变量名 | 说明 | 默认值 |
| --- | --- | --- |
| `ROADLIB_PROXY` | 代理地址（优先级最高） | 无 |
| `HTTPS_PROXY` / `HTTP_PROXY` | 系统代理（自动读取） | 无 |
| `ROADLIB_NOMINATIM_URL` | Nominatim 服务地址 | `https://nominatim.openstreetmap.org` |
| `ROADLIB_OVERPASS_URL` | Overpass API 地址 | `https://overpass-api.de/api/interpreter` |
| `ROADLIB_NOMINATIM_TIMEOUT` | Nominatim 请求超时（秒） | `30` |
| `ROADLIB_OVERPASS_TIMEOUT` | Overpass 请求超时（秒） | `180` |

示例（PowerShell）：

```powershell
$env:ROADLIB_PROXY = "http://127.0.0.1:7890"
$env:ROADLIB_NOMINATIM_TIMEOUT = "60"
python -m city_road_library.cli fetch --city "南京市" --limit 50
```

### 离线使用（推荐用于无法访问外网的机器）

**场景**：目标电脑处于校园网、公司内网等无法访问海外服务器的环境，且没有代理/VPN。

**工作流**：

1. **在能联网的机器上生成数据**：
   ```powershell
   python -m city_road_library.cli fetch --city "南京市" --limit 200 --reverse-geocode
   ```

2. **将整个项目复制到目标机器**（含 `data/` 文件夹）

3. **在目标机器上使用离线模式运行**：
   - **CLI**：添加 `--offline-fallback` 参数
     ```powershell
     python -m city_road_library.cli fetch --city "南京市" --limit 200 --offline-fallback
     ```
   - **Web/桌面**：勾选「离线模式」复选框

### 网络诊断

```powershell
# 检测高德地图连通性
python -m city_road_library.cli connectivity

# 检测 OSM 连通性
python -m city_road_library.cli connectivity --api osm

# 采集前先诊断
python -m city_road_library.cli fetch --city "南京市" --connectivity-check
```

诊断会分阶段检测 DNS → TCP → TLS → HTTP 各环节，帮助定位问题。

### 常见问题

| 问题 | 可能原因 | 解决方案 |
| --- | --- | --- |
| 连接超时 | 无法访问海外服务器 | 使用离线模式，或配置代理 |
| DNS 解析失败 | DNS 被屏蔽 | 更换 DNS，或使用代理 |
| SSL 握手失败 | 证书问题或中间人代理 | 检查代理设置，或临时关闭 SSL 验证 |

## 说明

本实验默认使用公开接口，不需要商业地图 API Key。OpenStreetMap 在不同城市的数据完整度不同，部分道路可能缺少街道和行政区标签；需要更高覆盖率时，可以替换或扩展为高德地图、百度地图或地方政府公开数据源。
