from __future__ import annotations

import os
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from .builder import PROJECT_ROOT, build_city_library, resolve_project_path


TABLE_COLUMNS = (
    ("road_name", "道路名称", 150),
    ("road_type", "类型", 70),
    ("street_name", "所属街道", 130),
    ("district_name", "所属行政区", 130),
    ("city_name", "所在城市", 100),
    ("source", "来源", 120),
    ("longitude", "经度", 110),
    ("latitude", "纬度", 110),
)


class RoadLibraryApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("城市地址路名库生成工具")
        self.geometry("1120x720")
        self.minsize(920, 600)

        self.result_queue: queue.Queue[tuple[str, object]] = queue.Queue()
        self.latest_files: dict[str, str] = {}

        self.city_var = tk.StringVar(value="南京市")
        self.limit_var = tk.IntVar(value=30)
        self.reverse_var = tk.BooleanVar(value=True)
        self.offline_var = tk.BooleanVar(value=False)
        self.api_source_var = tk.StringVar(value="amap")
        self.amap_key_var = tk.StringVar(value="")
        self.status_var = tk.StringVar(value="请输入城市并点击生成。")
        self.demo_text_var = tk.StringVar(value="我住在南京市中山北路附近，明天去北京东路。")
        self.demo_result_var = tk.StringVar(value="")

        self._build_widgets()
        self._check_connectivity_on_startup()

    def _build_widgets(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        header = ttk.Frame(self, padding=(14, 12, 14, 8))
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(0, weight=1)

        ttk.Label(header, text="城市地址路名库生成工具", font=("Microsoft YaHei UI", 18, "bold")).grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(
            header,
            text="输入城市后联网采集道路名称，生成道路名称、所属街道、所属行政区、所在城市等格式文件。",
            foreground="#667085",
        ).grid(row=1, column=0, sticky="w", pady=(4, 0))

        form = ttk.LabelFrame(self, text="采集参数", padding=(14, 12))
        form.grid(row=1, column=0, sticky="ew", padx=14, pady=(0, 10))
        form.columnconfigure(1, weight=1)

        ttk.Label(form, text="城市").grid(row=0, column=0, sticky="w", padx=(0, 8))
        ttk.Entry(form, textvariable=self.city_var, width=24).grid(row=0, column=1, sticky="ew", padx=(0, 12))

        ttk.Label(form, text="采集数量").grid(row=0, column=2, sticky="w", padx=(0, 8))
        ttk.Spinbox(form, from_=1, to=500, textvariable=self.limit_var, width=8).grid(
            row=0, column=3, sticky="w", padx=(0, 12)
        )

        ttk.Checkbutton(form, text="补全街道/行政区", variable=self.reverse_var).grid(
            row=0, column=4, sticky="w", padx=(0, 12)
        )

        ttk.Checkbutton(form, text="离线模式", variable=self.offline_var).grid(
            row=0, column=5, sticky="w", padx=(0, 12)
        )

        self.generate_btn = ttk.Button(form, text="生成路名库", command=self.generate_library)
        self.generate_btn.grid(row=0, column=6, sticky="e")

        self.progress = ttk.Progressbar(form, mode="indeterminate", length=160)
        self.progress.grid(row=1, column=0, columnspan=7, sticky="ew", pady=(12, 0))

        # 数据源选择行
        ttk.Label(form, text="数据源").grid(row=2, column=0, sticky="w", padx=(0, 8), pady=(8, 0))
        self.api_combo = ttk.Combobox(
            form, textvariable=self.api_source_var,
            values=["amap", "osm"], state="readonly", width=12,
        )
        self.api_combo.grid(row=2, column=1, sticky="w", padx=(0, 12), pady=(8, 0))
        self.api_combo.bind("<<ComboboxSelected>>", self._on_api_source_change)

        self.amap_key_label = ttk.Label(form, text="高德 Key")
        self.amap_key_label.grid(row=2, column=2, sticky="w", padx=(0, 8), pady=(8, 0))
        self.amap_key_entry = ttk.Entry(form, textvariable=self.amap_key_var, width=32)
        self.amap_key_entry.grid(row=2, column=3, columnspan=2, sticky="ew", padx=(0, 12), pady=(8, 0))

        table_frame = ttk.Frame(self, padding=(14, 0, 14, 8))
        table_frame.grid(row=2, column=0, sticky="nsew")
        table_frame.columnconfigure(0, weight=1)
        table_frame.rowconfigure(0, weight=1)

        self.tree = ttk.Treeview(
            table_frame,
            columns=[key for key, _, _ in TABLE_COLUMNS],
            show="headings",
            height=16,
        )
        for key, title, width in TABLE_COLUMNS:
            self.tree.heading(key, text=title)
            self.tree.column(key, width=width, minwidth=70, anchor="w")

        y_scroll = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        x_scroll = ttk.Scrollbar(table_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")

        bottom = ttk.Frame(self, padding=(14, 4, 14, 12))
        bottom.grid(row=3, column=0, sticky="ew")
        bottom.columnconfigure(0, weight=1)

        ttk.Label(bottom, textvariable=self.status_var, foreground="#475467").grid(row=0, column=0, sticky="w")
        ttk.Button(bottom, text="打开输出目录", command=self.open_output_folder).grid(row=0, column=1, padx=(10, 0))

        demo = ttk.LabelFrame(self, text="分词演示", padding=(14, 10))
        demo.grid(row=4, column=0, sticky="ew", padx=14, pady=(0, 14))
        demo.columnconfigure(1, weight=1)

        ttk.Label(demo, text="文本").grid(row=0, column=0, sticky="w", padx=(0, 8))
        ttk.Entry(demo, textvariable=self.demo_text_var).grid(row=0, column=1, sticky="ew", padx=(0, 8))
        ttk.Button(demo, text="使用词典分词", command=self.segment_demo).grid(row=0, column=2, sticky="e")
        ttk.Label(demo, textvariable=self.demo_result_var, foreground="#146c94").grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(8, 0)
        )

    def _check_connectivity_on_startup(self) -> None:
        """启动时在后台检测网络连通性，更新状态栏。"""
        def _check() -> None:
            try:
                from .osm_client import OsmRoadClient
                client = OsmRoadClient()
                results = client.check_connectivity(timeout=5)
                nominatim_status = results.get("Nominatim", "")
                if nominatim_status.startswith("✅"):
                    self.status_var.set("网络连通正常，可直接生成数据。")
                else:
                    self.status_var.set(
                        "⚠ 无法访问地图服务，建议勾选「离线模式」使用本地缓存。"
                        f"（{nominatim_status}）"
                    )
            except Exception:
                pass  # 静默处理，不打扰用户

        thread = threading.Thread(target=_check, daemon=True)
        thread.start()

    def _on_api_source_change(self, event: object = None) -> None:
        """数据源切换时显示/隐藏高德 Key 输入框。"""
        if self.api_source_var.get() == "amap":
            self.amap_key_label.grid()
            self.amap_key_entry.grid()
        else:
            self.amap_key_label.grid_remove()
            self.amap_key_entry.grid_remove()

    def generate_library(self) -> None:
        city = self.city_var.get().strip()
        if not city:
            messagebox.showwarning("提示", "请输入城市名称。")
            return

        try:
            limit = int(self.limit_var.get())
        except (TypeError, ValueError):
            messagebox.showwarning("提示", "采集数量必须是数字。")
            return

        self.generate_btn.configure(state="disabled")
        self.progress.start(10)
        self.status_var.set("正在联网采集并生成文件，请稍等...")
        self.demo_result_var.set("")

        worker = threading.Thread(
            target=self._generate_worker,
            args=(city, limit, self.reverse_var.get(), self.offline_var.get(),
                  self.api_source_var.get(), self.amap_key_var.get()),
            daemon=True,
        )
        worker.start()
        self.after(120, self._poll_result)

    def _generate_worker(self, city: str, limit: int, reverse_geocode: bool,
                         offline_fallback: bool, api_source: str, amap_key: str) -> None:
        try:
            result = build_city_library(
                city=city, limit=limit, reverse_geocode=reverse_geocode,
                offline_fallback=offline_fallback,
                api_source=api_source, amap_key=amap_key,
            )
        except Exception as exc:
            self.result_queue.put(("error", exc))
        else:
            self.result_queue.put(("success", result))

    def _poll_result(self) -> None:
        try:
            kind, payload = self.result_queue.get_nowait()
        except queue.Empty:
            self.after(120, self._poll_result)
            return

        self.progress.stop()
        self.generate_btn.configure(state="normal")

        if kind == "error":
            self.status_var.set("生成失败。")
            messagebox.showerror("生成失败", str(payload))
            return

        result = payload
        assert isinstance(result, dict)
        self.latest_files = dict(result["files"])
        self._fill_table(result["records"])
        self.status_var.set(
            f"生成完成：{result['city']}，共 {result['count']} 条记录。文件已保存到 data 目录。"
        )

    def _fill_table(self, records: list[dict]) -> None:
        for item in self.tree.get_children():
            self.tree.delete(item)
        for record in records:
            values = [record.get(key, "") for key, _, _ in TABLE_COLUMNS]
            self.tree.insert("", "end", values=values)

    def open_output_folder(self) -> None:
        data_dir = PROJECT_ROOT / "data"
        data_dir.mkdir(exist_ok=True)
        os.startfile(data_dir)

    def segment_demo(self) -> None:
        dict_path = self.latest_files.get("dict")
        if not dict_path:
            messagebox.showwarning("提示", "请先生成路名库，再进行分词演示。")
            return

        try:
            import jieba

            jieba.load_userdict(str(resolve_project_path(dict_path)))
            result = "/".join(jieba.cut(self.demo_text_var.get()))
        except Exception as exc:
            messagebox.showerror("分词失败", str(exc))
            return
        self.demo_result_var.set(result)


def main() -> None:
    app = RoadLibraryApp()
    app.mainloop()


if __name__ == "__main__":
    main()
