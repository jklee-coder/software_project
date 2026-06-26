from __future__ import annotations

import argparse
import json
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .builder import DATA_DIR, PROJECT_ROOT, build_city_library


INDEX_HTML = """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>城市地址路名库</title>
  <style>
    :root {
      --bg: #f6f7f9;
      --panel: #ffffff;
      --ink: #1f2933;
      --muted: #667085;
      --line: #d9dee7;
      --brand: #146c94;
      --brand-dark: #0f5676;
      --accent: #2f7d32;
      --warn: #9a5b00;
    }

    * { box-sizing: border-box; }

    body {
      margin: 0;
      background: var(--bg);
      color: var(--ink);
      font-family: "Microsoft YaHei", "Segoe UI", Arial, sans-serif;
      letter-spacing: 0;
    }

    header {
      background: #ffffff;
      border-bottom: 1px solid var(--line);
    }

    .wrap {
      width: min(1180px, calc(100% - 32px));
      margin: 0 auto;
    }

    .top {
      min-height: 72px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
    }

    h1 {
      margin: 0;
      font-size: 22px;
      font-weight: 700;
    }

    .subtitle {
      margin-top: 4px;
      color: var(--muted);
      font-size: 13px;
    }

    main {
      padding: 22px 0 34px;
    }

    .toolbar {
      display: grid;
      grid-template-columns: 1fr 100px 130px 120px 100px 120px 120px;
      gap: 12px;
      align-items: end;
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 16px;
    }

    label {
      display: block;
      font-size: 13px;
      color: #344054;
      margin-bottom: 6px;
    }

    input[type="text"],
    input[type="number"] {
      width: 100%;
      height: 38px;
      border: 1px solid #c8d0dc;
      border-radius: 6px;
      padding: 0 10px;
      font-size: 14px;
      background: #ffffff;
      color: var(--ink);
    }

    .checkline {
      height: 38px;
      display: flex;
      align-items: center;
      gap: 8px;
      border: 1px solid #c8d0dc;
      border-radius: 6px;
      padding: 0 10px;
      background: #ffffff;
      color: #344054;
      font-size: 14px;
      white-space: nowrap;
    }

    button {
      height: 38px;
      border: 0;
      border-radius: 6px;
      background: var(--brand);
      color: #ffffff;
      font-size: 14px;
      cursor: pointer;
    }

    button:hover { background: var(--brand-dark); }
    button:disabled { cursor: wait; opacity: 0.65; }

    .status {
      min-height: 42px;
      margin: 14px 0;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      color: var(--muted);
      font-size: 14px;
    }

    .status strong { color: var(--ink); }
    .status .ok { color: var(--accent); }
    .status .warn { color: var(--warn); }

    .downloads {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }

    .downloads a {
      display: inline-flex;
      align-items: center;
      height: 32px;
      padding: 0 10px;
      border: 1px solid #b7c3cf;
      border-radius: 6px;
      color: #1f4e6a;
      background: #ffffff;
      text-decoration: none;
      font-size: 13px;
    }

    .table-shell {
      overflow: auto;
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      min-height: 360px;
    }

    table {
      width: 100%;
      border-collapse: collapse;
      min-width: 900px;
      font-size: 14px;
    }

    th, td {
      border-bottom: 1px solid #edf0f5;
      padding: 10px 12px;
      text-align: left;
      white-space: nowrap;
    }

    th {
      position: sticky;
      top: 0;
      background: #f0f3f7;
      color: #344054;
      font-weight: 700;
    }

    tbody tr:hover { background: #f8fafc; }

    .empty {
      padding: 64px 20px;
      color: var(--muted);
      text-align: center;
      font-size: 14px;
    }

    @media (max-width: 820px) {
      .top { align-items: flex-start; flex-direction: column; padding: 16px 0; }
      .toolbar { grid-template-columns: 1fr; }
      .status { align-items: flex-start; flex-direction: column; }
    }
  </style>
</head>
<body>
  <header>
    <div class="wrap top">
      <div>
        <h1>城市地址路名库</h1>
        <div class="subtitle">输入城市后采集道路名称，生成所属街道、行政区、城市和分词词典文件</div>
      </div>
    </div>
  </header>

  <main class="wrap">
    <form id="fetchForm" class="toolbar">
      <div>
        <label for="city">城市</label>
        <input id="city" name="city" type="text" value="南京市" required />
      </div>
      <div>
        <label for="limit">采集数量</label>
        <input id="limit" name="limit" type="number" min="1" max="500" value="30" />
      </div>
      <div>
        <label>地址补全</label>
        <span class="checkline">
          <input id="reverse" name="reverse" type="checkbox" checked />
          <span>补全街道/行政区</span>
        </span>
      </div>
      <div>
        <label>离线模式</label>
        <span class="checkline">
          <input id="offline" name="offline" type="checkbox" />
          <span>网络失败时使用缓存</span>
        </span>
      </div>
      <div>
        <label for="apiSource">数据源</label>
        <select id="apiSource" name="apiSource" style="width:100%;height:38px;border:1px solid #c8d0dc;border-radius:6px;padding:0 10px;font-size:14px;background:#ffffff;color:#1f2933;">
          <option value="amap">高德地图</option>
          <option value="osm">OpenStreetMap</option>
        </select>
      </div>
      <div id="amapKeyGroup">
        <label for="amapKey">高德 Key</label>
        <input id="amapKey" name="amapKey" type="text" placeholder="输入高德 API Key" />
      </div>
      <button id="submitBtn" type="submit">生成路名库</button>
    </form>

    <div class="status">
      <div id="message">等待输入城市并生成数据。</div>
      <div id="downloads" class="downloads"></div>
    </div>

    <div class="table-shell">
      <table>
        <thead>
          <tr>
            <th>道路名称</th>
            <th>类型</th>
            <th>所属街道</th>
            <th>所属行政区</th>
            <th>所在城市</th>
            <th>来源</th>
            <th>经度</th>
            <th>纬度</th>
          </tr>
        </thead>
        <tbody id="rows">
          <tr><td class="empty" colspan="8">暂无数据</td></tr>
        </tbody>
      </table>
    </div>
  </main>

  <script>
    const form = document.getElementById("fetchForm");
    const rows = document.getElementById("rows");
    const message = document.getElementById("message");
    const downloads = document.getElementById("downloads");
    const submitBtn = document.getElementById("submitBtn");

    const labels = {
      csv: "下载 CSV",
      excel: "下载 Excel",
      json: "下载 JSON",
      dict: "下载 jieba 词典"
    };

    function htmlEscape(value) {
      return String(value ?? "").replace(/[&<>"']/g, char => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
      }[char]));
    }

    function renderRows(records) {
      if (!records.length) {
        rows.innerHTML = '<tr><td class="empty" colspan="8">没有采集到道路数据，请调大数量或更换城市。</td></tr>';
        return;
      }
      rows.innerHTML = records.map(item => `
        <tr>
          <td>${htmlEscape(item.road_name)}</td>
          <td>${htmlEscape(item.road_type)}</td>
          <td>${htmlEscape(item.street_name)}</td>
          <td>${htmlEscape(item.district_name)}</td>
          <td>${htmlEscape(item.city_name)}</td>
          <td>${htmlEscape(item.source)}</td>
          <td>${htmlEscape(item.longitude ?? "")}</td>
          <td>${htmlEscape(item.latitude ?? "")}</td>
        </tr>
      `).join("");
    }

    function renderDownloads(files) {
      downloads.innerHTML = Object.entries(files).map(([key, path]) =>
        `<a href="/download?file=${encodeURIComponent(path)}">${labels[key] || key}</a>`
      ).join("");
    }

    // 数据源切换：高德地图显示 Key 输入框，OSM 隐藏
    const apiSource = document.getElementById("apiSource");
    const amapKeyGroup = document.getElementById("amapKeyGroup");
    apiSource.addEventListener("change", function() {
      amapKeyGroup.style.display = this.value === "amap" ? "" : "none";
    });
    // 初始化：高德是默认选项，显示 Key 输入框
    amapKeyGroup.style.display = "block";

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const payload = {
        city: document.getElementById("city").value.trim(),
        limit: Number(document.getElementById("limit").value || 30),
        reverse_geocode: document.getElementById("reverse").checked,
        offline_fallback: document.getElementById("offline").checked,
        api_source: apiSource.value,
        amap_key: document.getElementById("amapKey").value.trim()
      };

      if (!payload.city) {
        message.innerHTML = '<span class="warn">请输入城市名称。</span>';
        return;
      }

      submitBtn.disabled = true;
      downloads.innerHTML = "";
      message.innerHTML = "正在联网采集并生成文件，启用地址补全时会稍慢...";

      try {
        const response = await fetch("/api/fetch", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload)
        });
        const result = await response.json();
        if (!response.ok) {
          throw new Error(result.error || "生成失败");
        }
        message.innerHTML = `<span class="ok">生成完成。</span> <strong>${htmlEscape(result.city)}</strong> 共 ${result.count} 条道路记录。`;
        renderRows(result.records);
        renderDownloads(result.files);
      } catch (error) {
        rows.innerHTML = '<tr><td class="empty" colspan="8">生成失败</td></tr>';
        message.innerHTML = `<span class="warn">${htmlEscape(error.message)}</span>`;
      } finally {
        submitBtn.disabled = false;
      }
    });
  </script>
</body>
</html>
"""


class RoadLibraryHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self._send_text(INDEX_HTML, "text/html; charset=utf-8")
            return
        if parsed.path == "/download":
            self._handle_download(parsed.query)
            return
        self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path != "/api/fetch":
            self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)
            return

        try:
            payload = self._read_json()
            result = build_city_library(
                city=str(payload.get("city", "")).strip(),
                limit=int(payload.get("limit", 30)),
                reverse_geocode=bool(payload.get("reverse_geocode", False)),
                offline_fallback=bool(payload.get("offline_fallback", False)),
                api_source=str(payload.get("api_source", "amap")),
                amap_key=str(payload.get("amap_key", "")),
            )
        except Exception as exc:
            self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            return
        self._send_json(result)

    def log_message(self, format: str, *args: object) -> None:
        print(f"{self.address_string()} - {format % args}")

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw or "{}")

    def _handle_download(self, query: str) -> None:
        requested = parse_qs(query).get("file", [""])[0]
        path = (PROJECT_ROOT / requested).resolve()
        if not _is_allowed_download(path) or not path.exists():
            self._send_json({"error": "File not found"}, HTTPStatus.NOT_FOUND)
            return

        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Disposition", f'attachment; filename="{path.name}"')
        self.send_header("Content-Length", str(path.stat().st_size))
        self.end_headers()
        with path.open("rb") as file:
            self.wfile.write(file.read())

    def _send_text(self, text: str, content_type: str, status: HTTPStatus = HTTPStatus.OK) -> None:
        data = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, payload: dict, status: HTTPStatus = HTTPStatus.OK) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def _is_allowed_download(path: Path) -> bool:
    try:
        path.relative_to(DATA_DIR.resolve())
    except ValueError:
        return False
    return path.suffix.lower() in {".csv", ".json", ".xlsx", ".txt"}


def run_server(host: str = "127.0.0.1", port: int = 8000) -> None:
    server = ThreadingHTTPServer((host, port), RoadLibraryHandler)
    print(f"城市地址路名库界面：http://{host}:{port}")
    server.serve_forever()


def main() -> None:
    parser = argparse.ArgumentParser(description="城市地址路名库 Web 界面")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    run_server(args.host, args.port)


if __name__ == "__main__":
    main()
