import csv
import io
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Any, Dict, List, Optional
import webbrowser

import requests
from PIL import Image, ImageTk

from charts import (
    DonutChart,
    HorizontalBarChart,
    PriceGaugeBar,
    ScatterChart,
    VerticalBarChart,
)
from db_manager import HouseDB

FONT_FAMILY = "Microsoft JhengHei UI"

# 彩色主題配色
COLORS = {
    "bg": "#F1F5FD",
    "card": "#FFFFFF",
    "header": "#312E81",
    "header_sub": "#C7D2FE",
    "border": "#E2E8F0",
    "text": "#1E293B",
    "muted": "#64748B",
    "indigo": "#4F46E5",
    "blue": "#2563EB",
    "cyan": "#0891B2",
    "emerald": "#059669",
    "amber": "#D97706",
    "orange": "#EA580C",
    "rose": "#E11D48",
    "violet": "#7C3AED",
    "row_even": "#FFFFFF",
    "row_odd": "#F8FAFF",
    "row_sel": "#DBEAFE",
}


class KpiCard(tk.Frame):
    """上方彩色強調條的 KPI 統計卡片。"""

    def __init__(self, parent, title: str, accent: str, value: str = "-", sub: str = ""):
        super().__init__(parent, bg=COLORS["card"], highlightthickness=1, highlightbackground=COLORS["border"])
        tk.Frame(self, bg=accent, height=5).pack(fill="x", side="top")
        body = tk.Frame(self, bg=COLORS["card"], padx=14, pady=10)
        body.pack(fill="both", expand=True)

        tk.Label(
            body, text=title, bg=COLORS["card"], fg=COLORS["muted"],
            font=(FONT_FAMILY, 9, "bold"), anchor="w",
        ).pack(fill="x")
        self.val_lbl = tk.Label(
            body, text=value, bg=COLORS["card"], fg=accent,
            font=(FONT_FAMILY, 16, "bold"), anchor="w",
        )
        self.val_lbl.pack(fill="x", pady=(2, 0))
        self.sub_lbl = tk.Label(
            body, text=sub, bg=COLORS["card"], fg=COLORS["muted"],
            font=(FONT_FAMILY, 8), anchor="w",
        )
        self.sub_lbl.pack(fill="x")

    def update_value(self, value: str, sub: str = ""):
        self.val_lbl.config(text=value)
        if sub is not None:
            self.sub_lbl.config(text=sub)


class HouseApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("🏠 桃園 591 買房／賣房查詢與行情視覺化系統")
        self.geometry("1360x840")
        self.minsize(1120, 700)
        self.configure(bg=COLORS["bg"])

        self.db = HouseDB()
        self.favorites: Dict[str, Dict[str, Any]] = {}
        self.current_rows: List[Dict[str, Any]] = []
        self.selected_item: Optional[Dict[str, Any]] = None
        self.thumb_photo = None
        self._img_token = 0

        # 查詢狀態
        self.sort_col = "id"
        self.sort_desc = False
        self.page = 1
        self.page_size = 50
        self.total_results = 0

        # 視覺化指標狀態
        self.chart_metric = "avg_unit"  # avg_unit or count

        self._setup_styles()
        self._init_database()
        self.filter_opts = self.db.get_filter_options()

        self._build_header()
        self._build_container()
        self._build_status_bar()

        self._build_buy_tab()
        self._build_sell_tab()
        self._build_viz_tab()
        self._build_fav_tab()

        self._switch_tab("buy")
        self.run_buy_search(reset_page=True)

    def _setup_styles(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(
            "House.Treeview",
            font=(FONT_FAMILY, 9),
            rowheight=28,
            background="#FFFFFF",
            fieldbackground="#FFFFFF",
            foreground=COLORS["text"],
            borderwidth=0,
        )
        style.configure(
            "House.Treeview.Heading",
            font=(FONT_FAMILY, 9, "bold"),
            background="#E0E7FF",
            foreground="#1E1B4B",
            relief="flat",
            padding=(6, 6),
        )
        style.map(
            "House.Treeview",
            background=[("selected", COLORS["row_sel"])],
            foreground=[("selected", "#1E3A8A")],
        )
        style.map(
            "House.Treeview.Heading",
            background=[("active", "#C7D2FE")],
        )

    def _init_database(self):
        info = self.db.ensure_clean_table(force_rebuild=False)
        self.db_info = info

    # ------------------------------------------------------------------
    # Header & Navigation
    # ------------------------------------------------------------------
    def _build_header(self):
        hdr = tk.Frame(self, bg=COLORS["header"], height=70)
        hdr.pack(fill="x", side="top")
        hdr.pack_propagate(False)

        left = tk.Frame(hdr, bg=COLORS["header"])
        left.pack(side="left", padx=20, pady=10)
        tk.Label(
            left, text="🏠 桃園買賣房智慧查詢系統",
            bg=COLORS["header"], fg="#FFFFFF",
            font=(FONT_FAMILY, 16, "bold"),
        ).pack(anchor="w")
        tk.Label(
            left,
            text=f"資料來源：houses.db（已清洗去重 {self.db_info['clean_count']:,} 筆／原始 {self.db_info['raw_count']:,} 筆）",
            bg=COLORS["header"], fg=COLORS["header_sub"],
            font=(FONT_FAMILY, 8),
        ).pack(anchor="w")

        nav = tk.Frame(hdr, bg=COLORS["header"])
        nav.pack(side="right", padx=18)

        self.nav_buttons: Dict[str, tk.Button] = {}
        tabs = [
            ("buy", "🔍 買房查詢", COLORS["blue"]),
            ("sell", "💰 賣房估價", COLORS["emerald"]),
            ("viz", "📊 數據視覺化", COLORS["violet"]),
            ("fav", "⭐ 收藏比較", COLORS["orange"]),
        ]
        for key, label, color in tabs:
            btn = tk.Button(
                nav, text=label, cursor="hand2",
                font=(FONT_FAMILY, 10, "bold"),
                relief="flat", bd=0, padx=14, pady=8,
                command=lambda k=key: self._switch_tab(k),
            )
            btn.pack(side="left", padx=4)
            btn._active_color = color
            self.nav_buttons[key] = btn

    def _build_container(self):
        self.container = tk.Frame(self, bg=COLORS["bg"])
        self.container.pack(fill="both", expand=True, padx=14, pady=(12, 6))
        self.tabs: Dict[str, tk.Frame] = {}

    def _build_status_bar(self):
        bar = tk.Frame(self, bg="#E2E8F0", height=26)
        bar.pack(fill="x", side="bottom")
        self.status_var = tk.StringVar(value="就緒")
        tk.Label(
            bar, textvariable=self.status_var, bg="#E2E8F0", fg="#334155",
            font=(FONT_FAMILY, 8), anchor="w", padx=12,
        ).pack(side="left", fill="x", expand=True)
        tk.Button(
            bar, text="🔄 重整清洗資料", bg="#CBD5E1", fg="#1E293B",
            font=(FONT_FAMILY, 8, "bold"), relief="flat", padx=10, cursor="hand2",
            command=self._rebuild_clean_db,
        ).pack(side="right", padx=8, pady=2)

    def _switch_tab(self, key: str):
        for k, frame in self.tabs.items():
            if k == key:
                frame.pack(fill="both", expand=True)
            else:
                frame.pack_forget()

        for k, btn in self.nav_buttons.items():
            if k == key:
                btn.config(bg=btn._active_color, fg="#FFFFFF", activebackground=btn._active_color, activeforeground="#FFFFFF")
            else:
                btn.config(bg="#4338CA", fg="#E0E7FF", activebackground="#4F46E5", activeforeground="#FFFFFF")

        if key == "viz":
            self.refresh_viz()
        elif key == "fav":
            self.refresh_fav_table()

    def _rebuild_clean_db(self):
        if not messagebox.askyesno("重整資料", "要重新從原始 taoyuan 資料表清洗與去重嗎？"):
            return
        self.status_var.set("正在重新清洗資料庫，請稍候...")
        self.update_idletasks()
        info = self.db.ensure_clean_table(force_rebuild=True)
        self.db_info = info
        self.filter_opts = self.db.get_filter_options()
        self.status_var.set(f"重整完成！共 {info['clean_count']:,} 筆（原始 {info['raw_count']:,} 筆）")
        self.run_buy_search(reset_page=True)
        self.refresh_viz()

    # ------------------------------------------------------------------
    # Tab 1: 買房查詢
    # ------------------------------------------------------------------
    def _build_buy_tab(self):
        tab = tk.Frame(self.container, bg=COLORS["bg"])
        self.tabs["buy"] = tab

        # 左側篩選面板
        left = tk.Frame(tab, bg=COLORS["card"], width=255, highlightthickness=1, highlightbackground=COLORS["border"])
        left.pack(side="left", fill="y", padx=(0, 12))
        left.pack_propagate(False)

        tk.Frame(left, bg=COLORS["blue"], height=5).pack(fill="x")
        f_inner = tk.Frame(left, bg=COLORS["card"], padx=14, pady=8)
        f_inner.pack(fill="both", expand=True)

        tk.Label(f_inner, text="🔎 條件篩選", bg=COLORS["card"], fg=COLORS["blue"], font=(FONT_FAMILY, 12, "bold")).pack(anchor="w", pady=(0, 4))

        self.f_keyword = tk.StringVar()
        self.f_district = tk.StringVar(value="全部區域")
        self.f_type = tk.StringVar(value="全部房型")
        self.f_rooms = tk.StringVar(value="不限")
        self.f_price_min = tk.StringVar()
        self.f_price_max = tk.StringVar()
        self.f_unit_min = tk.StringVar()
        self.f_unit_max = tk.StringVar()
        self.f_area_min = tk.StringVar()
        self.f_area_max = tk.StringVar()
        self.f_age_max = tk.StringVar()
        self.f_parking = tk.BooleanVar(value=False)

        def add_label(txt):
            tk.Label(f_inner, text=txt, bg=COLORS["card"], fg=COLORS["text"], font=(FONT_FAMILY, 9, "bold")).pack(anchor="w", pady=(4, 1))

        add_label("關鍵字（社區／路段／標題）")
        e_kw = tk.Entry(f_inner, textvariable=self.f_keyword, font=(FONT_FAMILY, 9), relief="solid", bd=1)
        e_kw.pack(fill="x", ipady=3)
        e_kw.bind("<Return>", lambda _e: self.run_buy_search(reset_page=True))

        add_label("行政區")
        ttk.Combobox(
            f_inner, textvariable=self.f_district, state="readonly",
            values=["全部區域"] + self.filter_opts["districts"],
            font=(FONT_FAMILY, 9),
        ).pack(fill="x")

        add_label("房型")
        ttk.Combobox(
            f_inner, textvariable=self.f_type, state="readonly",
            values=["全部房型"] + self.filter_opts["house_types"],
            font=(FONT_FAMILY, 9),
        ).pack(fill="x")

        add_label("格局（房數）")
        ttk.Combobox(
            f_inner, textvariable=self.f_rooms, state="readonly",
            values=["不限", "1房", "2房", "3房", "4房以上"],
            font=(FONT_FAMILY, 9),
        ).pack(fill="x")

        def add_range(label, v1, v2):
            add_label(label)
            row = tk.Frame(f_inner, bg=COLORS["card"])
            row.pack(fill="x")
            tk.Entry(row, textvariable=v1, width=8, font=(FONT_FAMILY, 9), relief="solid", bd=1).pack(side="left", expand=True, fill="x", ipady=2)
            tk.Label(row, text=" ~ ", bg=COLORS["card"], fg=COLORS["muted"]).pack(side="left")
            tk.Entry(row, textvariable=v2, width=8, font=(FONT_FAMILY, 9), relief="solid", bd=1).pack(side="left", expand=True, fill="x", ipady=2)

        add_range("總價區間（萬）", self.f_price_min, self.f_price_max)
        add_range("單價區間（萬/坪）", self.f_unit_min, self.f_unit_max)
        add_range("權狀坪數（坪）", self.f_area_min, self.f_area_max)

        add_label("屋齡上限（年）")
        tk.Entry(f_inner, textvariable=self.f_age_max, font=(FONT_FAMILY, 9), relief="solid", bd=1).pack(fill="x", ipady=2)

        tk.Checkbutton(
            f_inner, text="僅顯示含車位物件", variable=self.f_parking,
            bg=COLORS["card"], fg=COLORS["text"], font=(FONT_FAMILY, 9),
            activebackground=COLORS["card"],
        ).pack(anchor="w", pady=(5, 2))

        # 快速總價膠囊按鈕 (2x2 避免右側被裁切)
        add_label("快速預算")
        chips = tk.Frame(f_inner, bg=COLORS["card"])
        chips.pack(fill="x", pady=(2, 4))
        chip_defs = [
            ("千萬內", "", "1000", "#DCFCE7"),
            ("1000-2000", "1000", "2000", "#DBEAFE"),
            ("2000-3500", "2000", "3500", "#FEF3C7"),
            ("3500+", "3500", "", "#FFE4E6"),
        ]
        for idx, (text, pmin, pmax, bg) in enumerate(chip_defs):
            r, c = divmod(idx, 2)
            tk.Button(
                chips, text=text, bg=bg, fg="#1E293B",
                font=(FONT_FAMILY, 8, "bold"), relief="flat", cursor="hand2",
                pady=3,
                command=lambda a=pmin, b=pmax: self._quick_price(a, b),
            ).grid(row=r, column=c, sticky="ew", padx=2, pady=1)
        chips.columnconfigure(0, weight=1)
        chips.columnconfigure(1, weight=1)

        btn_row = tk.Frame(f_inner, bg=COLORS["card"])
        btn_row.pack(fill="x", pady=(6, 0))
        tk.Button(
            btn_row, text="🔍 開始查詢", bg=COLORS["blue"], fg="#FFFFFF",
            font=(FONT_FAMILY, 10, "bold"), relief="flat", cursor="hand2",
            pady=6, command=lambda: self.run_buy_search(reset_page=True),
        ).pack(fill="x", pady=(0, 5))
        tk.Button(
            btn_row, text="↺ 重設條件", bg="#E2E8F0", fg="#334155",
            font=(FONT_FAMILY, 9, "bold"), relief="flat", cursor="hand2",
            pady=4, command=self._reset_buy_filters,
        ).pack(fill="x")

        # 右側主內容
        right = tk.Frame(tab, bg=COLORS["bg"])
        right.pack(side="left", fill="both", expand=True)

        # KPI 列
        kpi_row = tk.Frame(right, bg=COLORS["bg"])
        kpi_row.pack(fill="x", pady=(0, 10))
        self.kpi_total = KpiCard(kpi_row, "符合筆數", COLORS["indigo"], "-")
        self.kpi_total.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.kpi_avg_price = KpiCard(kpi_row, "平均總價", COLORS["emerald"], "-")
        self.kpi_avg_price.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.kpi_avg_unit = KpiCard(kpi_row, "平均單價", COLORS["amber"], "-")
        self.kpi_avg_unit.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.kpi_med_unit = KpiCard(kpi_row, "中位數單價", COLORS["rose"], "-")
        self.kpi_med_unit.pack(side="left", fill="x", expand=True)

        # 表格卡片
        tbl_card = tk.Frame(right, bg=COLORS["card"], highlightthickness=1, highlightbackground=COLORS["border"])
        tbl_card.pack(fill="both", expand=True, pady=(0, 10))

        cols = [
            ("district", "區域", 72),
            ("title", "標題", 250),
            ("community", "社區", 110),
            ("total_price", "總價(萬)", 82),
            ("unit_price", "單價(萬/坪)", 88),
            ("area_total", "權狀(坪)", 76),
            ("layout", "格局", 88),
            ("age", "屋齡(年)", 68),
            ("house_type", "房型", 82),
        ]
        tree_wrap = tk.Frame(tbl_card, bg=COLORS["card"])
        tree_wrap.pack(fill="both", expand=True, padx=6, pady=(6, 2))

        self.tree = ttk.Treeview(
            tree_wrap, columns=[c[0] for c in cols], show="headings", style="House.Treeview"
        )
        vsb = ttk.Scrollbar(tree_wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        self.tree.tag_configure("even", background=COLORS["row_even"])
        self.tree.tag_configure("odd", background=COLORS["row_odd"])

        for key, label, width in cols:
            self.tree.heading(key, text=label, command=lambda k=key: self._on_sort(k))
            anchor = "e" if key in ("total_price", "unit_price", "area_total", "age") else "w"
            self.tree.column(key, width=width, anchor=anchor)

        self.tree.bind("<<TreeviewSelect>>", self._on_select_row)
        self.tree.bind("<Double-1>", lambda _e: self._open_selected_link())

        # 分頁列
        pager = tk.Frame(tbl_card, bg="#F8FAFC", height=36)
        pager.pack(fill="x", side="bottom")
        tk.Button(
            pager, text="◀ 上一頁", bg="#E0E7FF", fg="#312E81",
            font=(FONT_FAMILY, 8, "bold"), relief="flat", cursor="hand2", padx=10,
            command=lambda: self._change_page(-1),
        ).pack(side="left", padx=8, pady=5)
        self.page_lbl = tk.Label(pager, text="第 1 / 1 頁", bg="#F8FAFC", fg=COLORS["text"], font=(FONT_FAMILY, 9, "bold"))
        self.page_lbl.pack(side="left", padx=8)
        tk.Button(
            pager, text="下一頁 ▶", bg="#E0E7FF", fg="#312E81",
            font=(FONT_FAMILY, 8, "bold"), relief="flat", cursor="hand2", padx=10,
            command=lambda: self._change_page(1),
        ).pack(side="left", padx=4, pady=5)
        tk.Label(pager, text="提示：點擊欄位標題可排序；雙擊列可直接開啟 591", bg="#F8FAFC", fg=COLORS["muted"], font=(FONT_FAMILY, 8)).pack(side="right", padx=12)

        # 底部物件詳情預覽卡
        detail = tk.Frame(right, bg=COLORS["card"], height=150, highlightthickness=1, highlightbackground=COLORS["border"])
        detail.pack(fill="x")
        detail.pack_propagate(False)

        tk.Frame(detail, bg=COLORS["emerald"], width=5).pack(side="left", fill="y")

        thumb_wrap = tk.Frame(detail, bg="#F1F5F9", width=180, height=130)
        thumb_wrap.pack(side="left", padx=10, pady=10)
        thumb_wrap.pack_propagate(False)
        self.thumb_lbl = tk.Label(
            thumb_wrap, text="尚無預覽圖", bg="#F1F5F9", fg=COLORS["muted"],
            font=(FONT_FAMILY, 8),
        )
        self.thumb_lbl.pack(fill="both", expand=True)

        info_box = tk.Frame(detail, bg=COLORS["card"])
        info_box.pack(side="left", fill="both", expand=True, padx=6, pady=10)
        self.d_title = tk.Label(
            info_box, text="請在上方表格選擇一筆物件查看詳細資訊",
            bg=COLORS["card"], fg=COLORS["text"], font=(FONT_FAMILY, 11, "bold"), anchor="w",
        )
        self.d_title.pack(fill="x")
        self.d_meta = tk.Label(
            info_box, text="", bg=COLORS["card"], fg=COLORS["indigo"],
            font=(FONT_FAMILY, 9, "bold"), anchor="w",
        )
        self.d_meta.pack(fill="x", pady=(4, 2))
        self.d_addr = tk.Label(
            info_box, text="", bg=COLORS["card"], fg=COLORS["muted"],
            font=(FONT_FAMILY, 9), anchor="w",
        )
        self.d_addr.pack(fill="x")

        act_box = tk.Frame(detail, bg=COLORS["card"])
        act_box.pack(side="right", fill="y", padx=12, pady=14)
        tk.Button(
            act_box, text="🌐 開啟 591 連結", bg=COLORS["blue"], fg="#FFFFFF",
            font=(FONT_FAMILY, 9, "bold"), relief="flat", cursor="hand2",
            width=16, pady=5, command=self._open_selected_link,
        ).pack(pady=3)
        tk.Button(
            act_box, text="⭐ 加入收藏比較", bg=COLORS["orange"], fg="#FFFFFF",
            font=(FONT_FAMILY, 9, "bold"), relief="flat", cursor="hand2",
            width=16, pady=5, command=self._add_selected_fav,
        ).pack(pady=3)
        tk.Button(
            act_box, text="📋 複製物件摘要", bg=COLORS["emerald"], fg="#FFFFFF",
            font=(FONT_FAMILY, 9, "bold"), relief="flat", cursor="hand2",
            width=16, pady=5, command=self._copy_selected_summary,
        ).pack(pady=3)

    def _quick_price(self, pmin: str, pmax: str):
        self.f_price_min.set(pmin)
        self.f_price_max.set(pmax)
        self.run_buy_search(reset_page=True)

    def _reset_buy_filters(self):
        self.f_keyword.set("")
        self.f_district.set("全部區域")
        self.f_type.set("全部房型")
        self.f_rooms.set("不限")
        self.f_price_min.set("")
        self.f_price_max.set("")
        self.f_unit_min.set("")
        self.f_unit_max.set("")
        self.f_area_min.set("")
        self.f_area_max.set("")
        self.f_age_max.set("")
        self.f_parking.set(False)
        self.run_buy_search(reset_page=True)

    def _safe_num(self, var: tk.StringVar) -> Optional[float]:
        s = var.get().strip()
        if not s:
            return None
        try:
            return float(s.replace(",", ""))
        except ValueError:
            return None

    def run_buy_search(self, reset_page: bool = False):
        if reset_page:
            self.page = 1
        filters = {
            "keyword": self.f_keyword.get(),
            "district": self.f_district.get(),
            "house_type": self.f_type.get(),
            "rooms": self.f_rooms.get(),
            "price_min": self._safe_num(self.f_price_min),
            "price_max": self._safe_num(self.f_price_max),
            "unit_min": self._safe_num(self.f_unit_min),
            "unit_max": self._safe_num(self.f_unit_max),
            "area_min": self._safe_num(self.f_area_min),
            "area_max": self._safe_num(self.f_area_max),
            "age_max": self._safe_num(self.f_age_max),
            "parking_only": self.f_parking.get(),
        }
        res = self.db.search_houses(
            filters,
            sort_col=self.sort_col,
            sort_desc=self.sort_desc,
            page=self.page,
            page_size=self.page_size,
        )
        self.total_results = res["total"]
        self.current_rows = res["rows"]

        self.kpi_total.update_value(f"{res['total']:,} 筆", f"每頁顯示 {self.page_size} 筆")
        self.kpi_avg_price.update_value(
            f"{res['avg_total']:,.0f} 萬" if res["avg_total"] else "-",
            f"區間 {res['min_total']:,.0f} ~ {res['max_total']:,.0f} 萬" if res["min_total"] else "",
        )
        self.kpi_avg_unit.update_value(
            f"{res['avg_unit']:.2f} 萬/坪" if res["avg_unit"] else "-", "平均值"
        )
        self.kpi_med_unit.update_value(
            f"{res['median_unit']:.2f} 萬/坪" if res["median_unit"] else "-", "中位數"
        )

        self.tree.delete(*self.tree.get_children())
        for idx, r in enumerate(self.current_rows):
            tag = "even" if idx % 2 == 0 else "odd"
            self.tree.insert(
                "",
                "end",
                iid=str(idx),
                tags=(tag,),
                values=(
                    r["district"],
                    r["title"],
                    r["community"] or "-",
                    f"{r['total_price']:,.0f}" if r["total_price"] is not None else "-",
                    f"{r['unit_price']:.2f}" if r["unit_price"] is not None else "-",
                    f"{r['area_total']:.2f}" if r["area_total"] is not None else "-",
                    r["layout"] or "-",
                    f"{r['age']:.0f}" if r["age"] is not None else "-",
                    r["house_type"] or "-",
                ),
            )

        max_page = max(1, (self.total_results + self.page_size - 1) // self.page_size)
        self.page_lbl.config(text=f"第 {self.page} / {max_page} 頁（共 {self.total_results:,} 筆）")
        self.status_var.set(f"查詢完成：找到 {self.total_results:,} 筆符合物件")

    def _on_sort(self, col: str):
        if self.sort_col == col:
            self.sort_desc = not self.sort_desc
        else:
            self.sort_col = col
            self.sort_desc = False
        self.run_buy_search(reset_page=True)

    def _change_page(self, delta: int):
        max_page = max(1, (self.total_results + self.page_size - 1) // self.page_size)
        new_page = max(1, min(max_page, self.page + delta))
        if new_page != self.page:
            self.page = new_page
            self.run_buy_search(reset_page=False)

    def _on_select_row(self, _event=None):
        sel = self.tree.selection()
        if not sel:
            return
        idx = int(sel[0])
        if idx >= len(self.current_rows):
            return
        item = self.current_rows[idx]
        self.selected_item = item

        self.d_title.config(text=item["title"])
        tp = f"{item['total_price']:,.0f} 萬" if item["total_price"] else "-"
        up = f"{item['unit_price']:.2f} 萬/坪" if item["unit_price"] else "-"
        area = item["area_total_text"] or "-"
        age = item["age_text"] or "-"
        fl = item["floor_text"] or "-"
        pk = "含車位" if item["has_parking"] else "無車位註記"
        self.d_meta.config(text=f"總價 {tp}  ｜  單價 {up}  ｜  {area}  ｜  屋齡 {age}  ｜  樓層 {fl}  ｜  {pk}")
        comm = f"社區：{item['community']}  ｜  " if item["community"] else ""
        self.d_addr.config(text=f"{comm}區域：{item['district']}  ｜  地址：{item['address']}  ｜  格局：{item['layout'] or '-'}")

        self._load_thumbnail_async(item.get("image_url") or "")

    def _load_thumbnail_async(self, url: str):
        self._img_token += 1
        token = self._img_token
        self.thumb_lbl.config(image="", text="載入圖片中...")
        if not url:
            self.thumb_lbl.config(text="無預覽圖")
            return

        def worker():
            try:
                resp = requests.get(url, timeout=5)
                if resp.status_code != 200:
                    raise ValueError("HTTP error")
                im = Image.open(io.BytesIO(resp.content)).convert("RGB")
                im.thumbnail((170, 126))

                def apply_img():
                    if token == self._img_token and self.winfo_exists():
                        photo = ImageTk.PhotoImage(im)
                        self.thumb_photo = photo
                        self.thumb_lbl.config(image=photo, text="")

                try:
                    self.after(0, apply_img)
                except tk.TclError:
                    pass
            except Exception:
                try:
                    self.after(
                        0,
                        lambda: self.thumb_lbl.config(image="", text="圖片無法載入")
                        if token == self._img_token and self.winfo_exists()
                        else None,
                    )
                except tk.TclError:
                    pass

        threading.Thread(target=worker, daemon=True).start()

    def _open_selected_link(self):
        if self.selected_item and self.selected_item.get("link"):
            webbrowser.open(self.selected_item["link"])

    def _add_selected_fav(self):
        if not self.selected_item:
            return
        key = self.selected_item["link_key"]
        self.favorites[key] = self.selected_item
        self.status_var.set(f"已加入收藏！目前收藏 {len(self.favorites)} 筆")
        messagebox.showinfo("收藏成功", f"已將「{self.selected_item['title'][:28]}」加入收藏比較清單！")

    def _copy_selected_summary(self):
        if not self.selected_item:
            return
        r = self.selected_item
        txt = (
            f"【{r['district']}】{r['title']}\n"
            f"社區：{r['community'] or '-'}｜地址：{r['address']}\n"
            f"總價：{r['total_price_text']}｜單價：{r['unit_price_text'] or '-'}｜{r['area_total_text']}｜{r['layout']}｜{r['age_text']}\n"
            f"連結：{r['link']}"
        )
        self.clipboard_clear()
        self.clipboard_append(txt)
        self.status_var.set("已複製物件摘要到剪貼簿！")

    # ------------------------------------------------------------------
    # Tab 2: 賣房估價
    # ------------------------------------------------------------------
    def _build_sell_tab(self):
        tab = tk.Frame(self.container, bg=COLORS["bg"])
        self.tabs["sell"] = tab

        # 上方估價條件表單卡片
        form_card = tk.Frame(tab, bg=COLORS["card"], highlightthickness=1, highlightbackground=COLORS["border"])
        form_card.pack(fill="x", pady=(0, 12))
        tk.Frame(form_card, bg=COLORS["emerald"], height=5).pack(fill="x")

        body = tk.Frame(form_card, bg=COLORS["card"], padx=16, pady=12)
        body.pack(fill="x")

        tk.Label(
            body, text="💰 賣房行情估價與競品開價參考",
            bg=COLORS["card"], fg=COLORS["emerald"], font=(FONT_FAMILY, 12, "bold"),
        ).grid(row=0, column=0, columnspan=6, sticky="w", pady=(0, 8))

        self.s_district = tk.StringVar(value=self.filter_opts["districts"][0] if self.filter_opts["districts"] else "桃園區")
        self.s_type = tk.StringVar(value="電梯大樓")
        self.s_keyword = tk.StringVar()
        self.s_area = tk.StringVar(value="35")
        self.s_age = tk.StringVar(value="10")
        self.s_rooms = tk.StringVar(value="不限")
        self.s_parking = tk.BooleanVar(value=False)
        self.sell_sort_col = "unit_price"
        self.sell_sort_desc = False

        def field(row, col, label, widget):
            tk.Label(body, text=label, bg=COLORS["card"], fg=COLORS["text"], font=(FONT_FAMILY, 9, "bold")).grid(row=row, column=col, sticky="w", padx=(0, 6), pady=3)
            widget.grid(row=row + 1, column=col, sticky="ew", padx=(0, 12), pady=(0, 4))
            body.columnconfigure(col, weight=1)

        field(1, 0, "行政區", ttk.Combobox(body, textvariable=self.s_district, state="readonly", values=self.filter_opts["districts"], font=(FONT_FAMILY, 9)))
        field(1, 1, "房型", ttk.Combobox(body, textvariable=self.s_type, state="readonly", values=["全部房型"] + self.filter_opts["house_types"], font=(FONT_FAMILY, 9)))
        field(1, 2, "社區或路段（選填）", tk.Entry(body, textvariable=self.s_keyword, font=(FONT_FAMILY, 9), relief="solid", bd=1))
        field(1, 3, "權狀坪數（坪）", tk.Entry(body, textvariable=self.s_area, font=(FONT_FAMILY, 9), relief="solid", bd=1))
        field(1, 4, "屋齡（年，選填）", tk.Entry(body, textvariable=self.s_age, font=(FONT_FAMILY, 9), relief="solid", bd=1))
        field(1, 5, "房數", ttk.Combobox(body, textvariable=self.s_rooms, state="readonly", values=["不限", "1房", "2房", "3房", "4房以上"], font=(FONT_FAMILY, 9)))

        tk.Button(
            body, text="📊 立即估價與比對", bg=COLORS["emerald"], fg="#FFFFFF",
            font=(FONT_FAMILY, 10, "bold"), relief="flat", cursor="hand2",
            padx=16, pady=7, command=self.run_sell_estimate,
        ).grid(row=2, column=6, padx=(4, 6), pady=(0, 4))

        tk.Button(
            body, text="↺ 重設條件", bg="#E2E8F0", fg="#334155",
            font=(FONT_FAMILY, 9, "bold"), relief="flat", cursor="hand2",
            padx=12, pady=7, command=self._reset_sell_filters,
        ).grid(row=2, column=7, padx=(0, 0), pady=(0, 4))

        tk.Checkbutton(
            body, text="僅顯示含車位物件", variable=self.s_parking,
            bg=COLORS["card"], fg=COLORS["text"], font=(FONT_FAMILY, 9),
            activebackground=COLORS["card"],
        ).grid(row=3, column=0, columnspan=3, sticky="w", pady=(2, 0))

        # KPI 列
        kpi_row = tk.Frame(tab, bg=COLORS["bg"])
        kpi_row.pack(fill="x", pady=(0, 10))
        self.s_kpi_cnt = KpiCard(kpi_row, "相似競品數", COLORS["indigo"], "-")
        self.s_kpi_cnt.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.s_kpi_unit = KpiCard(kpi_row, "建議單價區間 (P25–P75)", COLORS["emerald"], "-")
        self.s_kpi_unit.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.s_kpi_med = KpiCard(kpi_row, "市場中位數單價", COLORS["amber"], "-")
        self.s_kpi_med.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.s_kpi_est = KpiCard(kpi_row, "預估總價區間", COLORS["rose"], "-")
        self.s_kpi_est.pack(side="left", fill="x", expand=True)

        # 單價分佈條
        gauge_card = tk.Frame(tab, bg=COLORS["card"], height=98, highlightthickness=1, highlightbackground=COLORS["border"])
        gauge_card.pack(fill="x", pady=(0, 10))
        gauge_card.pack_propagate(False)
        self.gauge_bar = PriceGaugeBar(gauge_card, bg=COLORS["card"])
        self.gauge_bar.pack(fill="both", expand=True)

        # 相似物件表格
        tbl_card = tk.Frame(tab, bg=COLORS["card"], highlightthickness=1, highlightbackground=COLORS["border"])
        tbl_card.pack(fill="both", expand=True)
        tk.Label(
            tbl_card, text="  🏘️ 同區／同條件相似在售物件（點擊欄位標題可排序；雙擊開啟 591 連結）",
            bg="#ECFDF5", fg="#065F46", font=(FONT_FAMILY, 9, "bold"), anchor="w", pady=6,
        ).pack(fill="x")

        cols = [
            ("title", "標題", 290),
            ("community", "社區", 120),
            ("total_price", "開價(萬)", 88),
            ("unit_price", "單價(萬/坪)", 92),
            ("area_total", "權狀(坪)", 82),
            ("layout", "格局", 92),
            ("age", "屋齡(年)", 70),
            ("address", "地址", 140),
        ]
        wrap = tk.Frame(tbl_card, bg=COLORS["card"])
        wrap.pack(fill="both", expand=True, padx=6, pady=6)
        self.sell_tree = ttk.Treeview(wrap, columns=[c[0] for c in cols], show="headings", style="House.Treeview")
        vsb = ttk.Scrollbar(wrap, orient="vertical", command=self.sell_tree.yview)
        self.sell_tree.configure(yscrollcommand=vsb.set)
        self.sell_tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        self.sell_tree.tag_configure("even", background=COLORS["row_even"])
        self.sell_tree.tag_configure("odd", background=COLORS["row_odd"])
        for k, lbl, w in cols:
            self.sell_tree.heading(k, text=lbl, command=lambda col=k: self._on_sell_sort(col))
            self.sell_tree.column(k, width=w, anchor="e" if k in ("total_price", "unit_price", "area_total", "age") else "w")
        self.sell_items: List[Dict[str, Any]] = []
        self.sell_tree.bind("<Double-1>", self._open_sell_item)

    def _reset_sell_filters(self):
        self.s_district.set(self.filter_opts["districts"][0] if self.filter_opts["districts"] else "桃園區")
        self.s_type.set("全部房型")
        self.s_keyword.set("")
        self.s_area.set("")
        self.s_age.set("")
        self.s_rooms.set("不限")
        self.s_parking.set(False)
        self.sell_sort_col = "unit_price"
        self.sell_sort_desc = False
        self.sell_items = []
        self.sell_tree.delete(*self.sell_tree.get_children())
        self.s_kpi_cnt.update_value("-", "")
        self.s_kpi_unit.update_value("-", "")
        self.s_kpi_med.update_value("-", "")
        self.s_kpi_est.update_value("-", "")
        self.gauge_bar.set_stats(None)
        self.status_var.set("已重設賣房估價條件")

    def run_sell_estimate(self):
        area = self._safe_num(self.s_area)
        age = self._safe_num(self.s_age)
        res = self.db.estimate_sell(
            district=self.s_district.get(),
            house_type=self.s_type.get(),
            keyword=self.s_keyword.get(),
            target_area=area,
            target_age=age,
            rooms=self.s_rooms.get(),
            parking_only=self.s_parking.get(),
        )
        self.sell_items = res["items"]
        self.sell_sort_col = "unit_price"
        self.sell_sort_desc = False
        self.sell_tree.delete(*self.sell_tree.get_children())

        if res["count"] == 0 or not res["stats"]:
            self.s_kpi_cnt.update_value("0 筆", "請放寬條件重試")
            self.s_kpi_unit.update_value("-", "")
            self.s_kpi_med.update_value("-", "")
            self.s_kpi_est.update_value("-", "")
            self.gauge_bar.set_stats(None)
            return

        s = res["stats"]
        self.s_kpi_cnt.update_value(f"{res['count']:,} 筆", f"顯示前 {len(self.sell_items)} 筆競品")
        self.s_kpi_unit.update_value(f"{s['unit_p25']:.1f} ~ {s['unit_p75']:.1f}", "萬/坪（主流開價）")
        self.s_kpi_med.update_value(f"{s['unit_median']:.2f} 萬/坪", f"平均 {s['unit_avg']:.2f} 萬/坪")
        if s["est_low"] and s["est_high"]:
            self.s_kpi_est.update_value(f"{s['est_low']:,.0f} ~ {s['est_high']:,.0f} 萬", f"中位估值 {s['est_mid']:,.0f} 萬")
        else:
            self.s_kpi_est.update_value("請輸入坪數", "以計算預估總價")

        self.gauge_bar.set_stats(s)
        self._render_sell_table()
        self.status_var.set(f"估價完成：比對 {res['count']:,} 筆相似物件")

    def _on_sell_sort(self, col: str):
        if not self.sell_items:
            return
        if self.sell_sort_col == col:
            self.sell_sort_desc = not self.sell_sort_desc
        else:
            self.sell_sort_col = col
            self.sell_sort_desc = False

        numeric_cols = {"total_price", "unit_price", "area_total", "age"}
        if col in numeric_cols:
            non_null = [r for r in self.sell_items if r.get(col) is not None]
            nulls = [r for r in self.sell_items if r.get(col) is None]
            non_null.sort(key=lambda r: float(r[col]), reverse=self.sell_sort_desc)
            self.sell_items = non_null + nulls
        else:
            self.sell_items.sort(key=lambda r: str(r.get(col) or ""), reverse=self.sell_sort_desc)

        self._render_sell_table()

    def _render_sell_table(self):
        self.sell_tree.delete(*self.sell_tree.get_children())
        for idx, r in enumerate(self.sell_items):
            self.sell_tree.insert(
                "", "end", iid=str(idx), tags=("even" if idx % 2 == 0 else "odd",),
                values=(
                    r["title"],
                    r["community"] or "-",
                    f"{r['total_price']:,.0f}" if r["total_price"] else "-",
                    f"{r['unit_price']:.2f}" if r["unit_price"] else "-",
                    f"{r['area_total']:.2f}" if r["area_total"] else "-",
                    r["layout"] or "-",
                    f"{r['age']:.0f}" if r["age"] is not None else "-",
                    r["address"] or "-",
                ),
            )

    def _open_sell_item(self, _event=None):
        sel = self.sell_tree.selection()
        if not sel:
            return
        idx = int(sel[0])
        if idx < len(self.sell_items) and self.sell_items[idx].get("link"):
            webbrowser.open(self.sell_items[idx]["link"])

    # ------------------------------------------------------------------
    # Tab 3: 數據視覺化
    # ------------------------------------------------------------------
    def _build_viz_tab(self):
        tab = tk.Frame(self.container, bg=COLORS["bg"])
        self.tabs["viz"] = tab

        top = tk.Frame(tab, bg=COLORS["card"], highlightthickness=1, highlightbackground=COLORS["border"])
        top.pack(fill="x", pady=(0, 10))
        tk.Frame(top, bg=COLORS["violet"], height=4).pack(fill="x")
        bar = tk.Frame(top, bg=COLORS["card"], padx=14, pady=8)
        bar.pack(fill="x")

        tk.Label(bar, text="📊 數據視覺化儀表板", bg=COLORS["card"], fg=COLORS["violet"], font=(FONT_FAMILY, 12, "bold")).pack(side="left")
        tk.Label(bar, text="  篩選區域：", bg=COLORS["card"], fg=COLORS["text"], font=(FONT_FAMILY, 9, "bold")).pack(side="left", padx=(14, 4))

        self.v_district = tk.StringVar(value="全部區域")
        cb = ttk.Combobox(
            bar, textvariable=self.v_district, state="readonly", width=14,
            values=["全部區域"] + self.filter_opts["districts"], font=(FONT_FAMILY, 9),
        )
        cb.pack(side="left")
        cb.bind("<<ComboboxSelected>>", lambda _e: self.refresh_viz())

        self.v_metric_btn = tk.Button(
            bar, text="切換指標：目前【平均單價】", bg=COLORS["indigo"], fg="#FFFFFF",
            font=(FONT_FAMILY, 9, "bold"), relief="flat", cursor="hand2", padx=12, pady=4,
            command=self._toggle_chart_metric,
        )
        self.v_metric_btn.pack(side="right", padx=6)

        tk.Label(
            bar, text="（滑鼠移到圖表上可查看詳細數值）",
            bg=COLORS["card"], fg=COLORS["muted"], font=(FONT_FAMILY, 8),
        ).pack(side="right", padx=8)

        # KPI 列
        kpi_row = tk.Frame(tab, bg=COLORS["bg"])
        kpi_row.pack(fill="x", pady=(0, 10))
        self.v_kpi_cnt = KpiCard(kpi_row, "物件總數", COLORS["violet"], "-")
        self.v_kpi_cnt.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.v_kpi_unit = KpiCard(kpi_row, "平均單價", COLORS["cyan"], "-")
        self.v_kpi_unit.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.v_kpi_total = KpiCard(kpi_row, "平均總價", COLORS["emerald"], "-")
        self.v_kpi_total.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.v_kpi_age = KpiCard(kpi_row, "平均屋齡", COLORS["amber"], "-")
        self.v_kpi_age.pack(side="left", fill="x", expand=True)

        # 2x2 圖表區
        grid = tk.Frame(tab, bg=COLORS["bg"])
        grid.pack(fill="both", expand=True)
        grid.rowconfigure(0, weight=1)
        grid.rowconfigure(1, weight=1)
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        def make_card(r, c, border_top_color):
            card = tk.Frame(grid, bg=COLORS["card"], highlightthickness=1, highlightbackground=COLORS["border"])
            card.grid(row=r, column=c, sticky="nsew", padx=(0 if c == 0 else 5, 5 if c == 0 else 0), pady=(0 if r == 0 else 5, 5 if r == 0 else 0))
            tk.Frame(card, bg=border_top_color, height=3).pack(fill="x")
            return card

        c1 = make_card(0, 0, COLORS["indigo"])
        self.chart_district = HorizontalBarChart(c1, title="各行政區平均單價 (萬/坪)", unit=" 萬")
        self.chart_district.pack(fill="both", expand=True, padx=4, pady=4)

        c2 = make_card(0, 1, COLORS["emerald"])
        self.chart_hist = VerticalBarChart(c2, title="總價分佈區間 (筆數)")
        self.chart_hist.pack(fill="both", expand=True, padx=4, pady=4)

        c3 = make_card(1, 0, COLORS["rose"])
        self.chart_donut = DonutChart(c3, title="房型佔比")
        self.chart_donut.pack(fill="both", expand=True, padx=4, pady=4)

        c4 = make_card(1, 1, COLORS["amber"])
        self.chart_scatter = ScatterChart(c4, title="屋齡 vs 單價分佈趨勢 (抽樣)")
        self.chart_scatter.pack(fill="both", expand=True, padx=4, pady=4)

    def _toggle_chart_metric(self):
        self.chart_metric = "count" if self.chart_metric == "avg_unit" else "avg_unit"
        label = "物件數量" if self.chart_metric == "count" else "平均單價"
        self.v_metric_btn.config(text=f"切換指標：目前【{label}】")
        self.refresh_viz()

    def refresh_viz(self):
        dist = self.v_district.get()
        data = self.db.get_dashboard_data(dist)

        kpi = data["kpi"]
        self.v_kpi_cnt.update_value(f"{kpi.get('count', 0):,} 筆", dist)
        self.v_kpi_unit.update_value(f"{kpi.get('avg_unit') or 0:.2f} 萬/坪", "有效單價平均")
        self.v_kpi_total.update_value(f"{kpi.get('avg_total') or 0:,.0f} 萬", "總價平均")
        self.v_kpi_age.update_value(f"{kpi.get('avg_age') or 0:.1f} 年", "平均屋齡")

        if self.chart_metric == "avg_unit":
            items = sorted(data["by_district"], key=lambda x: x["avg_unit"] or 0, reverse=True)
            bar_data = [
                {
                    "label": x["district"],
                    "value": float(x["avg_unit"] or 0),
                    "tooltip": f"{x['district']}\n平均單價：{x['avg_unit']} 萬/坪\n物件數：{x['count']:,} 筆",
                }
                for x in items
            ]
            self.chart_district.set_data(bar_data, unit=" 萬", title="各行政區平均單價 (萬/坪)")
        else:
            items = sorted(data["by_district"], key=lambda x: x["count"] or 0, reverse=True)
            bar_data = [
                {
                    "label": x["district"],
                    "value": int(x["count"] or 0),
                    "tooltip": f"{x['district']}\n物件數：{x['count']:,} 筆\n平均單價：{x['avg_unit']} 萬/坪",
                }
                for x in items
            ]
            self.chart_district.set_data(bar_data, unit=" 筆", title="各行政區物件數量")

        self.chart_hist.set_data(data["price_hist"])
        self.chart_donut.set_data(data["by_type"])
        self.chart_scatter.set_data(data["scatter"])
        self.status_var.set(f"視覺化圖表已更新（範圍：{dist}）")

    # ------------------------------------------------------------------
    # Tab 4: 收藏比較
    # ------------------------------------------------------------------
    def _build_fav_tab(self):
        tab = tk.Frame(self.container, bg=COLORS["bg"])
        self.tabs["fav"] = tab

        top = tk.Frame(tab, bg=COLORS["card"], highlightthickness=1, highlightbackground=COLORS["border"])
        top.pack(fill="x", pady=(0, 10))
        tk.Frame(top, bg=COLORS["orange"], height=4).pack(fill="x")
        bar = tk.Frame(top, bg=COLORS["card"], padx=14, pady=10)
        bar.pack(fill="x")
        tk.Label(bar, text="⭐ 我的收藏比較清單", bg=COLORS["card"], fg=COLORS["orange"], font=(FONT_FAMILY, 12, "bold")).pack(side="left")

        tk.Button(
            bar, text="📤 匯出 CSV", bg=COLORS["emerald"], fg="#FFFFFF",
            font=(FONT_FAMILY, 9, "bold"), relief="flat", cursor="hand2", padx=12, pady=5,
            command=self._export_fav_csv,
        ).pack(side="right", padx=4)
        tk.Button(
            bar, text="🗑 移除所選", bg=COLORS["rose"], fg="#FFFFFF",
            font=(FONT_FAMILY, 9, "bold"), relief="flat", cursor="hand2", padx=12, pady=5,
            command=self._remove_fav,
        ).pack(side="right", padx=4)
        tk.Button(
            bar, text="🌐 開啟連結", bg=COLORS["blue"], fg="#FFFFFF",
            font=(FONT_FAMILY, 9, "bold"), relief="flat", cursor="hand2", padx=12, pady=5,
            command=self._open_fav_link,
        ).pack(side="right", padx=4)

        card = tk.Frame(tab, bg=COLORS["card"], highlightthickness=1, highlightbackground=COLORS["border"])
        card.pack(fill="both", expand=True)
        cols = [
            ("district", "區域", 76),
            ("title", "標題", 280),
            ("community", "社區", 110),
            ("total_price", "總價(萬)", 88),
            ("unit_price", "單價(萬/坪)", 92),
            ("area_total", "權狀(坪)", 80),
            ("layout", "格局", 92),
            ("age", "屋齡(年)", 70),
            ("house_type", "房型", 86),
        ]
        wrap = tk.Frame(card, bg=COLORS["card"])
        wrap.pack(fill="both", expand=True, padx=8, pady=8)
        self.fav_tree = ttk.Treeview(wrap, columns=[c[0] for c in cols], show="headings", style="House.Treeview")
        vsb = ttk.Scrollbar(wrap, orient="vertical", command=self.fav_tree.yview)
        self.fav_tree.configure(yscrollcommand=vsb.set)
        self.fav_tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        self.fav_tree.tag_configure("even", background=COLORS["row_even"])
        self.fav_tree.tag_configure("odd", background=COLORS["row_odd"])
        for k, lbl, w in cols:
            self.fav_tree.heading(k, text=lbl)
            self.fav_tree.column(k, width=w, anchor="e" if k in ("total_price", "unit_price", "area_total", "age") else "w")
        self.fav_tree.bind("<Double-1>", lambda _e: self._open_fav_link())

    def refresh_fav_table(self):
        self.fav_tree.delete(*self.fav_tree.get_children())
        for idx, (key, r) in enumerate(self.favorites.items()):
            self.fav_tree.insert(
                "", "end", iid=key, tags=("even" if idx % 2 == 0 else "odd",),
                values=(
                    r["district"],
                    r["title"],
                    r["community"] or "-",
                    f"{r['total_price']:,.0f}" if r["total_price"] else "-",
                    f"{r['unit_price']:.2f}" if r["unit_price"] else "-",
                    f"{r['area_total']:.2f}" if r["area_total"] else "-",
                    r["layout"] or "-",
                    f"{r['age']:.0f}" if r["age"] is not None else "-",
                    r["house_type"] or "-",
                ),
            )

    def _open_fav_link(self):
        sel = self.fav_tree.selection()
        if not sel:
            return
        item = self.favorites.get(sel[0])
        if item and item.get("link"):
            webbrowser.open(item["link"])

    def _remove_fav(self):
        sel = self.fav_tree.selection()
        if not sel:
            return
        for k in sel:
            self.favorites.pop(k, None)
        self.refresh_fav_table()
        self.status_var.set(f"已移除收藏，剩餘 {len(self.favorites)} 筆")

    def _export_fav_csv(self):
        if not self.favorites:
            messagebox.showinfo("提示", "目前沒有收藏物件可匯出。")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV 檔案", "*.csv")],
            initialfile="591_favorites.csv",
        )
        if not path:
            return
        fields = ["district", "title", "community", "address", "total_price", "unit_price", "area_total", "layout", "age", "house_type", "link"]
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
            writer.writeheader()
            for r in self.favorites.values():
                writer.writerow(r)
        messagebox.showinfo("匯出成功", f"已匯出 {len(self.favorites)} 筆收藏至：\n{path}")


if __name__ == "__main__":
    app = HouseApp()
    app.mainloop()
