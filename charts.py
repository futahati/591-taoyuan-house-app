import math
import tkinter as tk
from typing import Dict, List, Optional

FONT_FAMILY = "Microsoft JhengHei UI"

PALETTE = [
    "#6366F1",  # Indigo
    "#06B6D4",  # Cyan
    "#10B981",  # Emerald
    "#F59E0B",  # Amber
    "#F43F5E",  # Rose
    "#8B5CF6",  # Violet
    "#EC4899",  # Pink
    "#3B82F6",  # Blue
    "#14B8A6",  # Teal
    "#F97316",  # Orange
    "#84CC16",  # Lime
    "#0EA5E9",  # Sky
    "#A855F7",  # Purple
]


class _BaseChart(tk.Canvas):
    def __init__(self, parent, title: str = "", bg: str = "#FFFFFF", **kwargs):
        kwargs.setdefault("width", 240)
        kwargs.setdefault("height", 160)
        super().__init__(parent, bg=bg, highlightthickness=0, **kwargs)
        self.title = title
        self._bg = bg
        self._tooltip_win: Optional[tk.Toplevel] = None
        self._tooltip_items: List[tuple] = []
        self.bind("<Configure>", self._on_resize)
        self.bind("<Motion>", self._on_motion)
        self.bind("<Leave>", self._hide_tooltip)

    def _on_resize(self, _event=None):
        self.redraw()

    def redraw(self):
        pass

    def _show_tooltip(self, event, text: str):
        if not text:
            self._hide_tooltip()
            return
        if self._tooltip_win is None:
            self._tooltip_win = tk.Toplevel(self)
            self._tooltip_win.wm_overrideredirect(True)
            self._tooltip_win.attributes("-topmost", True)
            lbl = tk.Label(
                self._tooltip_win,
                text=text,
                bg="#1E293B",
                fg="#FFFFFF",
                font=(FONT_FAMILY, 9, "bold"),
                padx=8,
                pady=4,
                relief="flat",
                justify="left",
            )
            lbl.pack()
            self._tooltip_lbl = lbl
        else:
            self._tooltip_lbl.config(text=text)
        x = event.x_root + 14
        y = event.y_root + 10
        self._tooltip_win.wm_geometry(f"+{x}+{y}")

    def _hide_tooltip(self, _event=None):
        if self._tooltip_win is not None:
            self._tooltip_win.destroy()
            self._tooltip_win = None

    def _on_motion(self, event):
        for kind, bounds, text in reversed(self._tooltip_items):
            if kind == "rect":
                x1, y1, x2, y2 = bounds
                if x1 <= event.x <= x2 and y1 <= event.y <= y2:
                    self._show_tooltip(event, text)
                    return
            elif kind == "circle":
                cx, cy, r = bounds
                if (event.x - cx) ** 2 + (event.y - cy) ** 2 <= (r + 4) ** 2:
                    self._show_tooltip(event, text)
                    return
            elif kind == "wedge":
                cx, cy, r_in, r_out, start_deg, extent_deg = bounds
                dx = event.x - cx
                dy = cy - event.y
                dist = math.hypot(dx, dy)
                if r_in <= dist <= r_out:
                    ang = math.degrees(math.atan2(dy, dx)) % 360
                    s = start_deg % 360
                    e = (s + extent_deg) % 360
                    hit = (
                        (s <= ang <= e)
                        if s <= e
                        else (ang >= s or ang <= e)
                    )
                    if hit:
                        self._show_tooltip(event, text)
                        return
        self._hide_tooltip()


class HorizontalBarChart(_BaseChart):
    def __init__(self, parent, title: str = "", unit: str = "", **kwargs):
        super().__init__(parent, title=title, **kwargs)
        self.unit = unit
        self._data: List[Dict] = []

    def set_data(self, data: List[Dict], unit: str = "", title: str = ""):
        self._data = data
        if unit:
            self.unit = unit
        if title:
            self.title = title
        self.redraw()

    def redraw(self):
        self.delete("all")
        self._tooltip_items = []
        w = max(self.winfo_width(), 220)
        h = max(self.winfo_height(), 180)

        self.create_text(
            14, 16, text=self.title, anchor="w",
            fill="#1E293B", font=(FONT_FAMILY, 11, "bold"),
        )
        if not self._data:
            self.create_text(w / 2, h / 2, text="無資料", fill="#94A3B8", font=(FONT_FAMILY, 10))
            return

        left_pad = 72
        right_pad = 64
        top_pad = 38
        bottom_pad = 14
        usable_w = max(40, w - left_pad - right_pad)
        usable_h = max(60, h - top_pad - bottom_pad)
        n = len(self._data)
        row_h = usable_h / n
        bar_h = max(8, min(20, row_h * 0.64))
        max_val = max(d.get("value", 0) or 0 for d in self._data) or 1

        for i, d in enumerate(self._data):
            val = d.get("value", 0) or 0
            label = str(d.get("label", ""))
            color = PALETTE[i % len(PALETTE)]
            cy = top_pad + i * row_h + row_h / 2
            y1 = cy - bar_h / 2
            y2 = cy + bar_h / 2
            bw = max(2, (val / max_val) * usable_w)

            self.create_text(
                left_pad - 8, cy, text=label, anchor="e",
                fill="#334155", font=(FONT_FAMILY, 9),
            )
            # 背景軌道
            self.create_rectangle(
                left_pad, y1, left_pad + usable_w, y2,
                fill="#F1F5F9", outline="",
            )
            # 彩色長條
            self.create_rectangle(
                left_pad, y1, left_pad + bw, y2,
                fill=color, outline="",
            )
            val_str = f"{val:,.1f}{self.unit}" if isinstance(val, float) else f"{val:,}{self.unit}"
            self.create_text(
                left_pad + bw + 6, cy, text=val_str, anchor="w",
                fill="#1E293B", font=(FONT_FAMILY, 8, "bold"),
            )
            tip = d.get("tooltip") or f"{label}\n{val_str}"
            self._tooltip_items.append(("rect", (left_pad, y1, left_pad + usable_w, y2), tip))


class VerticalBarChart(_BaseChart):
    def __init__(self, parent, title: str = "", **kwargs):
        super().__init__(parent, title=title, **kwargs)
        self._data: List[Dict] = []

    def set_data(self, data: List[Dict]):
        self._data = data
        self.redraw()

    def redraw(self):
        self.delete("all")
        self._tooltip_items = []
        w = max(self.winfo_width(), 220)
        h = max(self.winfo_height(), 180)

        self.create_text(
            14, 16, text=self.title, anchor="w",
            fill="#1E293B", font=(FONT_FAMILY, 11, "bold"),
        )
        if not self._data:
            self.create_text(w / 2, h / 2, text="無資料", fill="#94A3B8", font=(FONT_FAMILY, 10))
            return

        left_pad = 44
        right_pad = 16
        top_pad = 46
        bottom_pad = 46
        usable_w = max(40, w - left_pad - right_pad)
        usable_h = max(40, h - top_pad - bottom_pad)
        n = len(self._data)
        slot_w = usable_w / n
        bar_w = max(12, min(46, slot_w * 0.62))
        max_val = max(d.get("count", 0) or 0 for d in self._data) or 1

        # 橫向格線
        for g in range(4):
            gy = top_pad + usable_h * (g / 3)
            self.create_line(left_pad, gy, w - right_pad, gy, fill="#E2E8F0", dash=(3, 3))
            gv = int(round(max_val * (1 - g / 3)))
            self.create_text(
                left_pad - 6, gy, text=f"{gv:,}", anchor="e",
                fill="#64748B", font=(FONT_FAMILY, 8),
            )

        for i, d in enumerate(self._data):
            val = d.get("count", 0) or 0
            label = str(d.get("label", ""))
            color = PALETTE[i % len(PALETTE)]
            cx = left_pad + i * slot_w + slot_w / 2
            x1 = cx - bar_w / 2
            x2 = cx + bar_w / 2
            bh = (val / max_val) * usable_h
            y2 = top_pad + usable_h
            y1 = y2 - bh

            self.create_rectangle(x1, y1, x2, y2, fill=color, outline="")
            self.create_text(
                cx, y1 - 8, text=f"{val:,}", anchor="s",
                fill="#1E293B", font=(FONT_FAMILY, 8, "bold"),
            )
            short_lbl = label.replace("萬", "")
            self.create_text(
                cx, y2 + 12, text=short_lbl, anchor="n",
                fill="#475569", font=(FONT_FAMILY, 8),
            )
            self._tooltip_items.append(
                ("rect", (x1, top_pad, x2, y2), f"{label}\n物件數：{val:,} 筆")
            )


class DonutChart(_BaseChart):
    def __init__(self, parent, title: str = "", **kwargs):
        super().__init__(parent, title=title, **kwargs)
        self._data: List[Dict] = []

    def set_data(self, data: List[Dict]):
        self._data = data
        self.redraw()

    def redraw(self):
        self.delete("all")
        self._tooltip_items = []
        w = max(self.winfo_width(), 220)
        h = max(self.winfo_height(), 180)

        self.create_text(
            14, 16, text=self.title, anchor="w",
            fill="#1E293B", font=(FONT_FAMILY, 11, "bold"),
        )
        total = sum(d.get("count", 0) or 0 for d in self._data)
        if not self._data or total == 0:
            self.create_text(w / 2, h / 2, text="無資料", fill="#94A3B8", font=(FONT_FAMILY, 10))
            return

        # 合併超過 6 項的長尾
        items = sorted(self._data, key=lambda x: x.get("count", 0), reverse=True)
        if len(items) > 6:
            head = items[:5]
            other_cnt = sum(x.get("count", 0) for x in items[5:])
            head.append({"label": "其他", "count": other_cnt})
            items = head

        legend_w = min(160, w * 0.42)
        chart_w = w - legend_w
        cx = chart_w / 2 + 6
        cy = (h + 26) / 2
        r_out = max(36, min(chart_w, h - 54) * 0.42)
        r_in = r_out * 0.54

        start = 90.0
        for i, d in enumerate(items):
            cnt = d.get("count", 0) or 0
            label = str(d.get("label", ""))
            pct = cnt / total * 100
            extent = max(0.5, (cnt / total) * 359.99)
            color = PALETTE[i % len(PALETTE)]

            self.create_arc(
                cx - r_out, cy - r_out, cx + r_out, cy + r_out,
                start=start, extent=-extent, fill=color, outline="#FFFFFF", width=2,
            )
            # Tk arc counterclockwise math for tooltip
            self._tooltip_items.append(
                (
                    "wedge",
                    (cx, cy, r_in, r_out, (start - extent) % 360, extent),
                    f"{label}\n{cnt:,} 筆 ({pct:.1f}%)",
                )
            )
            start -= extent

        # 內圈挖空
        self.create_oval(
            cx - r_in, cy - r_in, cx + r_in, cy + r_in,
            fill=self._bg, outline="",
        )
        self.create_text(
            cx, cy - 8, text=f"{total:,}", fill="#1E293B",
            font=(FONT_FAMILY, 12, "bold"),
        )
        self.create_text(
            cx, cy + 12, text="總物件數", fill="#64748B",
            font=(FONT_FAMILY, 8),
        )

        # 右側圖例
        lx = chart_w + 8
        ly_start = max(44, cy - len(items) * 14)
        for i, d in enumerate(items):
            cnt = d.get("count", 0) or 0
            pct = cnt / total * 100
            color = PALETTE[i % len(PALETTE)]
            ly = ly_start + i * 26
            self.create_rectangle(lx, ly, lx + 12, ly + 12, fill=color, outline="")
            self.create_text(
                lx + 18, ly + 6,
                text=f"{d['label']}  {pct:.1f}%",
                anchor="w", fill="#334155", font=(FONT_FAMILY, 9),
            )


class ScatterChart(_BaseChart):
    def __init__(self, parent, title: str = "", x_label: str = "屋齡(年)", y_label: str = "單價(萬/坪)", **kwargs):
        super().__init__(parent, title=title, **kwargs)
        self.x_label = x_label
        self.y_label = y_label
        self._data: List[Dict] = []

    def set_data(self, data: List[Dict]):
        self._data = data
        self.redraw()

    def redraw(self):
        self.delete("all")
        self._tooltip_items = []
        w = max(self.winfo_width(), 220)
        h = max(self.winfo_height(), 180)

        self.create_text(
            14, 16, text=self.title, anchor="w",
            fill="#1E293B", font=(FONT_FAMILY, 11, "bold"),
        )
        if not self._data:
            self.create_text(w / 2, h / 2, text="無資料", fill="#94A3B8", font=(FONT_FAMILY, 10))
            return

        left_pad = 48
        right_pad = 20
        top_pad = 42
        bottom_pad = 40
        usable_w = max(40, w - left_pad - right_pad)
        usable_h = max(40, h - top_pad - bottom_pad)

        xs = [d["x"] for d in self._data]
        ys = [d["y"] for d in self._data]
        max_x = max(xs) or 1
        max_y = max(ys) or 1
        min_y = min(0, min(ys))

        # 格線與刻度
        for g in range(5):
            gy = top_pad + usable_h * (g / 4)
            yv = max_y - (max_y - min_y) * (g / 4)
            self.create_line(left_pad, gy, w - right_pad, gy, fill="#E2E8F0", dash=(3, 3))
            self.create_text(left_pad - 6, gy, text=f"{yv:.0f}", anchor="e", fill="#64748B", font=(FONT_FAMILY, 8))

        for g in range(5):
            gx = left_pad + usable_w * (g / 4)
            xv = max_x * (g / 4)
            self.create_text(gx, top_pad + usable_h + 12, text=f"{xv:.0f}", anchor="n", fill="#64748B", font=(FONT_FAMILY, 8))

        self.create_text(
            left_pad + usable_w / 2, h - 10, text=self.x_label,
            fill="#475569", font=(FONT_FAMILY, 8, "bold"),
        )
        self.create_text(
            left_pad + 4, top_pad - 12, text=self.y_label, anchor="w",
            fill="#475569", font=(FONT_FAMILY, 8),
        )

        # 彩色圓點（依屋齡變色：新屋翠綠/藍 → 老屋橘/紅）
        for d in self._data:
            px = left_pad + (d["x"] / max_x) * usable_w
            py = top_pad + usable_h - ((d["y"] - min_y) / max(1, max_y - min_y)) * usable_h
            age = d["x"]
            if age <= 5:
                color = "#10B981"
            elif age <= 15:
                color = "#3B82F6"
            elif age <= 30:
                color = "#F59E0B"
            else:
                color = "#F43F5E"
            r = 4
            self.create_oval(px - r, py - r, px + r, py + r, fill=color, outline="#FFFFFF", width=0.5)
            tip = f"{d.get('label', '')}\n屋齡：{d['x']:.0f} 年｜單價：{d['y']:.2f} 萬/坪"
            self._tooltip_items.append(("circle", (px, py, r), tip))


class PriceGaugeBar(_BaseChart):
    """賣房估價用的單價區間彩色示意條。"""

    def __init__(self, parent, **kwargs):
        super().__init__(parent, title="", **kwargs)
        self._stats: Optional[Dict] = None

    def set_stats(self, stats: Optional[Dict]):
        self._stats = stats
        self.redraw()

    def redraw(self):
        self.delete("all")
        self._tooltip_items = []
        w = max(self.winfo_width(), 280)
        h = max(self.winfo_height(), 86)

        if not self._stats:
            self.create_text(w / 2, h / 2, text="輸入條件後顯示行情單價分佈區間", fill="#94A3B8", font=(FONT_FAMILY, 10))
            return

        s = self._stats
        lo = s["unit_min"]
        hi = s["unit_max"]
        span = max(0.1, hi - lo)
        pad_x = 34
        bar_w = w - pad_x * 2
        bar_y = 38
        bar_h = 18

        def to_x(val: float) -> float:
            return pad_x + max(0.0, min(1.0, (val - lo) / span)) * bar_w

        # 底軌
        self.create_rectangle(pad_x, bar_y, pad_x + bar_w, bar_y + bar_h, fill="#E2E8F0", outline="")
        # P25 - P75 建議區間（漸層感分段）
        x_p25 = to_x(s["unit_p25"])
        x_med = to_x(s["unit_median"])
        x_p75 = to_x(s["unit_p75"])
        self.create_rectangle(x_p25, bar_y, x_med, bar_y + bar_h, fill="#10B981", outline="")
        self.create_rectangle(x_med, bar_y, x_p75, bar_y + bar_h, fill="#3B82F6", outline="")

        # 標記中位數
        self.create_line(x_med, bar_y - 6, x_med, bar_y + bar_h + 6, fill="#1E293B", width=3)
        self.create_text(
            x_med, bar_y - 12,
            text=f"中位數 {s['unit_median']:.2f} 萬/坪",
            fill="#1E293B", font=(FONT_FAMILY, 9, "bold"),
        )

        # 下方刻度
        for val, lbl, color in [
            (lo, f"最低 {lo:.1f}", "#64748B"),
            (s["unit_p25"], f"P25 {s['unit_p25']:.1f}", "#059669"),
            (s["unit_p75"], f"P75 {s['unit_p75']:.1f}", "#2563EB"),
            (hi, f"最高 {hi:.1f}", "#64748B"),
        ]:
            vx = to_x(val)
            self.create_line(vx, bar_y + bar_h, vx, bar_y + bar_h + 6, fill=color, width=2)
            self.create_text(vx, bar_y + bar_h + 16, text=lbl, fill=color, font=(FONT_FAMILY, 8, "bold"))
