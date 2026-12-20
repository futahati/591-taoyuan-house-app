import re
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

DB_PATH = Path(__file__).resolve().parent / "houses.db"
CLEAN_TABLE = "taoyuan_clean"

RE_NUM = re.compile(r"([0-9]+(?:,[0-9]+)*(?:\.[0-9]+)?)")
RE_LAYOUT = re.compile(r"(?:(\d+)房)?(?:(\d+)廳)?(?:(\d+)衛)?")
RE_FLOOR = re.compile(r"([^/]+)/(\d+)F?")


def _parse_float(text: Optional[str]) -> Optional[float]:
    if not text:
        return None
    m = RE_NUM.search(str(text))
    if not m:
        return None
    try:
        return float(m.group(1).replace(",", ""))
    except ValueError:
        return None


def _parse_layout(text: Optional[str]) -> Tuple[Optional[int], Optional[int], Optional[int]]:
    if not text:
        return None, None, None
    m = RE_LAYOUT.search(str(text))
    if not m:
        return None, None, None
    rooms = int(m.group(1)) if m.group(1) else None
    halls = int(m.group(2)) if m.group(2) else None
    baths = int(m.group(3)) if m.group(3) else None
    return rooms, halls, baths


def _parse_floor(text: Optional[str]) -> Tuple[Optional[int], Optional[int]]:
    if not text:
        return None, None
    s = str(text).strip()
    m = RE_FLOOR.search(s)
    if not m:
        return None, None
    cur_raw, total_raw = m.group(1).strip(), m.group(2).strip()
    total = int(total_raw) if total_raw.isdigit() else None
    cur = None
    m_cur = re.search(r"(-?\d+)", cur_raw)
    if m_cur:
        cur = int(m_cur.group(1))
        if cur_raw.upper().startswith("B"):
            cur = -abs(cur)
    return cur, total


def _clean_title(text: Optional[str]) -> str:
    if not text:
        return ""
    s = str(text).strip()
    if s.endswith("NEW"):
        s = s[:-3].strip()
    return s


def _canonical_url(url: Optional[str]) -> str:
    if not url:
        return ""
    return str(url).split("?")[0].strip()


class HouseDB:
    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = Path(db_path)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30)
        conn.row_factory = sqlite3.Row
        return conn

    def ensure_clean_table(self, force_rebuild: bool = False) -> Dict[str, int]:
        """建立/更新清洗與去重後的 taoyuan_clean 表，保留原始 taoyuan 表不變。"""
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM taoyuan")
            raw_count = cur.fetchone()[0]

            exists = (
                cur.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
                    (CLEAN_TABLE,),
                ).fetchone()
                is not None
            )

            if exists and not force_rebuild:
                clean_count = cur.execute(f"SELECT COUNT(*) FROM {CLEAN_TABLE}").fetchone()[0]
                if clean_count > 0:
                    return {"raw_count": raw_count, "clean_count": clean_count, "rebuilt": 0}

            cur.execute(f"DROP TABLE IF EXISTS {CLEAN_TABLE}")
            cur.execute(
                f"""
                CREATE TABLE {CLEAN_TABLE} (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    district TEXT,
                    title TEXT,
                    address TEXT,
                    community TEXT,
                    total_price_text TEXT,
                    total_price REAL,
                    parking_note TEXT,
                    has_parking INTEGER,
                    unit_price_text TEXT,
                    unit_price REAL,
                    link TEXT,
                    link_key TEXT UNIQUE,
                    image_url TEXT,
                    house_type TEXT,
                    layout TEXT,
                    rooms INTEGER,
                    halls INTEGER,
                    baths INTEGER,
                    area_total_text TEXT,
                    area_total REAL,
                    area_main_text TEXT,
                    area_main REAL,
                    age_text TEXT,
                    age REAL,
                    floor_text TEXT,
                    floor_cur INTEGER,
                    floor_total INTEGER
                )
                """
            )

            rows = cur.execute(
                """
                SELECT
                    "區域", "標題", "地址", "社區", "總價", "車位說明", "單價",
                    "連結", "圖片", "房型", "格局", "權狀", "主建", "屋齡", "樓層"
                FROM taoyuan
                """
            ).fetchall()

            seen = set()
            batch: List[Tuple[Any, ...]] = []
            for r in rows:
                link = r[7] or ""
                link_key = _canonical_url(link) or f"row_{len(seen)}_{r[1]}"
                if link_key in seen:
                    continue
                seen.add(link_key)

                total_price = _parse_float(r[4])
                unit_price = _parse_float(r[6])
                area_total = _parse_float(r[11])
                area_main = _parse_float(r[12])
                age_text = r[13] or ""
                age = _parse_float(r[13])
                # 校正誤填的民國建屋年（例如：114年 → 2026年為民國115年 → 屋齡1年）
                CURRENT_ROC_YEAR = 115
                if age is not None and 70 <= age <= CURRENT_ROC_YEAR:
                    fixed_age = CURRENT_ROC_YEAR - int(age)
                    age_text = f"{fixed_age}年 (原誤填{int(age)}年)"
                    age = float(fixed_age)
                rooms, halls, baths = _parse_layout(r[10])
                floor_cur, floor_total = _parse_floor(r[14])
                has_parking = 1 if (r[5] and "車位" in str(r[5])) else 0

                # 若單價缺值但總價與權狀都有，做參考計算（保留原始文字為空）
                if unit_price is None and total_price and area_total and area_total > 0:
                    calc_up = round(total_price / area_total, 2)
                    if 1 <= calc_up <= 300:
                        unit_price = calc_up

                batch.append(
                    (
                        r[0] or "未分類",
                        _clean_title(r[1]),
                        r[2] or "",
                        r[3] or "",
                        r[4] or "",
                        total_price,
                        r[5] or "",
                        has_parking,
                        r[6] or "",
                        unit_price,
                        link,
                        link_key,
                        r[8] or "",
                        r[9] or "其他",
                        r[10] or "",
                        rooms,
                        halls,
                        baths,
                        r[11] or "",
                        area_total,
                        r[12] or "",
                        area_main,
                        age_text,
                        age,
                        r[14] or "",
                        floor_cur,
                        floor_total,
                    )
                )

            cur.executemany(
                f"""
                INSERT OR IGNORE INTO {CLEAN_TABLE} (
                    district, title, address, community, total_price_text, total_price,
                    parking_note, has_parking, unit_price_text, unit_price, link, link_key,
                    image_url, house_type, layout, rooms, halls, baths,
                    area_total_text, area_total, area_main_text, area_main,
                    age_text, age, floor_text, floor_cur, floor_total
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                batch,
            )

            # 建立常用索引加速查詢
            for col in ["district", "house_type", "total_price", "unit_price", "area_total", "age", "rooms", "has_parking"]:
                cur.execute(f"CREATE INDEX IF NOT EXISTS idx_clean_{col} ON {CLEAN_TABLE} ({col})")

            conn.commit()
            clean_count = cur.execute(f"SELECT COUNT(*) FROM {CLEAN_TABLE}").fetchone()[0]
            return {"raw_count": raw_count, "clean_count": clean_count, "rebuilt": 1}

    def get_filter_options(self) -> Dict[str, List[str]]:
        with self._connect() as conn:
            districts = [
                r[0]
                for r in conn.execute(
                    f"SELECT district, COUNT(*) c FROM {CLEAN_TABLE} GROUP BY district ORDER BY c DESC"
                ).fetchall()
            ]
            house_types = [
                r[0]
                for r in conn.execute(
                    f"SELECT house_type, COUNT(*) c FROM {CLEAN_TABLE} GROUP BY house_type ORDER BY c DESC"
                ).fetchall()
            ]
        return {"districts": districts, "house_types": house_types}

    def _build_where(self, filters: Dict[str, Any]) -> Tuple[str, List[Any]]:
        clauses: List[str] = []
        params: List[Any] = []

        district = filters.get("district")
        if district and district != "全部區域":
            clauses.append("district = ?")
            params.append(district)

        house_type = filters.get("house_type")
        if house_type and house_type != "全部房型":
            clauses.append("house_type = ?")
            params.append(house_type)

        keyword = (filters.get("keyword") or "").strip()
        if keyword:
            like = f"%{keyword}%"
            clauses.append("(title LIKE ? OR address LIKE ? OR community LIKE ?)")
            params.extend([like, like, like])

        for key, col, op in [
            ("price_min", "total_price", ">="),
            ("price_max", "total_price", "<="),
            ("unit_min", "unit_price", ">="),
            ("unit_max", "unit_price", "<="),
            ("area_min", "area_total", ">="),
            ("area_max", "area_total", "<="),
            ("age_max", "age", "<="),
        ]:
            val = filters.get(key)
            if val is not None and val != "":
                clauses.append(f"{col} {op} ?")
                params.append(float(val))

        rooms = filters.get("rooms")
        if rooms and rooms != "不限":
            if rooms == "4房以上":
                clauses.append("rooms >= 4")
            else:
                try:
                    n = int(str(rooms).replace("房", ""))
                    clauses.append("rooms = ?")
                    params.append(n)
                except ValueError:
                    pass

        if filters.get("parking_only"):
            clauses.append("has_parking = 1")

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        return where_sql, params

    def search_houses(
        self,
        filters: Dict[str, Any],
        sort_col: str = "id",
        sort_desc: bool = False,
        page: int = 1,
        page_size: int = 50,
    ) -> Dict[str, Any]:
        allowed_sorts = {
            "id": "id",
            "district": "district",
            "title": "title",
            "community": "community",
            "total_price": "total_price",
            "unit_price": "unit_price",
            "area_total": "area_total",
            "age": "age",
            "rooms": "rooms",
            "house_type": "house_type",
        }
        col_sql = allowed_sorts.get(sort_col, "id")
        dir_sql = "DESC" if sort_desc else "ASC"
        null_order = f"CASE WHEN {col_sql} IS NULL THEN 1 ELSE 0 END, {col_sql} {dir_sql}"

        where_sql, params = self._build_where(filters)
        offset = max(0, (page - 1) * page_size)

        with self._connect() as conn:
            total = conn.execute(
                f"SELECT COUNT(*) FROM {CLEAN_TABLE} {where_sql}", params
            ).fetchone()[0]

            kpi = conn.execute(
                f"""
                SELECT
                    AVG(total_price) AS avg_total,
                    AVG(unit_price) AS avg_unit,
                    MIN(total_price) AS min_total,
                    MAX(total_price) AS max_total
                FROM {CLEAN_TABLE} {where_sql}
                """,
                params,
            ).fetchone()

            # 中位數單價
            up_rows = [
                r[0]
                for r in conn.execute(
                    f"""
                    SELECT unit_price FROM {CLEAN_TABLE}
                    {where_sql} {'AND' if where_sql else 'WHERE'} unit_price IS NOT NULL
                    ORDER BY unit_price
                    """,
                    params,
                ).fetchall()
            ]
            median_unit = None
            if up_rows:
                mid = len(up_rows) // 2
                median_unit = (
                    up_rows[mid]
                    if len(up_rows) % 2 == 1
                    else (up_rows[mid - 1] + up_rows[mid]) / 2.0
                )

            rows = conn.execute(
                f"""
                SELECT * FROM {CLEAN_TABLE}
                {where_sql}
                ORDER BY {null_order}
                LIMIT ? OFFSET ?
                """,
                params + [page_size, offset],
            ).fetchall()

        return {
            "total": total,
            "avg_total": kpi["avg_total"],
            "avg_unit": kpi["avg_unit"],
            "min_total": kpi["min_total"],
            "max_total": kpi["max_total"],
            "median_unit": median_unit,
            "rows": [dict(r) for r in rows],
        }

    def estimate_sell(
        self,
        district: str,
        house_type: str = "全部房型",
        keyword: str = "",
        target_area: Optional[float] = None,
        target_age: Optional[float] = None,
        rooms: str = "不限",
        parking_only: bool = False,
    ) -> Dict[str, Any]:
        """賣房行情估價：依條件尋找相似物件並回傳統計區間與可比清單。"""
        filters: Dict[str, Any] = {
            "district": district,
            "house_type": house_type,
            "keyword": keyword,
            "rooms": rooms,
            "parking_only": parking_only,
        }
        if target_area and target_area > 0:
            filters["area_min"] = max(1.0, target_area * 0.78)
            filters["area_max"] = target_area * 1.22
        if target_age is not None and target_age >= 0:
            filters["age_max"] = target_age + 8

        where_sql, params = self._build_where(filters)
        with self._connect() as conn:
            rows = conn.execute(
                f"""
                SELECT * FROM {CLEAN_TABLE}
                {where_sql} {'AND' if where_sql else 'WHERE'} unit_price IS NOT NULL AND unit_price BETWEEN 5 AND 180
                ORDER BY unit_price ASC
                """,
                params,
            ).fetchall()

        items = [dict(r) for r in rows]
        count = len(items)
        if count == 0:
            return {"count": 0, "items": [], "stats": None}

        unit_prices = [x["unit_price"] for x in items if x["unit_price"] is not None]
        total_prices = sorted([x["total_price"] for x in items if x["total_price"] is not None])

        def pct(arr: List[float], p: float) -> float:
            idx = int(round((len(arr) - 1) * p))
            return arr[max(0, min(len(arr) - 1, idx))]

        stats = {
            "unit_min": unit_prices[0],
            "unit_p25": pct(unit_prices, 0.25),
            "unit_median": pct(unit_prices, 0.5),
            "unit_avg": sum(unit_prices) / len(unit_prices),
            "unit_p75": pct(unit_prices, 0.75),
            "unit_max": unit_prices[-1],
            "total_p25": pct(total_prices, 0.25) if total_prices else None,
            "total_median": pct(total_prices, 0.5) if total_prices else None,
            "total_p75": pct(total_prices, 0.75) if total_prices else None,
            "est_low": round(pct(unit_prices, 0.25) * target_area, 0) if target_area else None,
            "est_mid": round(pct(unit_prices, 0.5) * target_area, 0) if target_area else None,
            "est_high": round(pct(unit_prices, 0.75) * target_area, 0) if target_area else None,
            "unit_prices": unit_prices,
        }
        return {"count": count, "items": items[:80], "stats": stats}

    def get_dashboard_data(self, district: str = "全部區域") -> Dict[str, Any]:
        """取得數據視覺化所需的各項統計資料。"""
        with self._connect() as conn:
            # 1. 各行政區統計（永遠顯示全桃園方便比較）
            by_district = [
                dict(r)
                for r in conn.execute(
                    f"""
                    SELECT
                        district,
                        COUNT(*) AS count,
                        ROUND(AVG(CASE WHEN unit_price BETWEEN 5 AND 180 THEN unit_price END), 2) AS avg_unit,
                        ROUND(AVG(CASE WHEN total_price BETWEEN 50 AND 30000 THEN total_price END), 0) AS avg_total
                    FROM {CLEAN_TABLE}
                    GROUP BY district
                    ORDER BY avg_unit DESC
                    """
                ).fetchall()
            ]

            where_sql = ""
            params: List[Any] = []
            if district and district != "全部區域":
                where_sql = "WHERE district = ?"
                params = [district]

            # 2. 總價分佈區間
            price_bins = [
                ("800萬以下", 0, 800),
                ("800-1200萬", 800, 1200),
                ("1200-1600萬", 1200, 1600),
                ("1600-2200萬", 1600, 2200),
                ("2200-3000萬", 2200, 3000),
                ("3000-4500萬", 3000, 4500),
                ("4500萬以上", 4500, 999999),
            ]
            hist_data = []
            for label, lo, hi in price_bins:
                extra = f"{where_sql} {'AND' if where_sql else 'WHERE'} total_price >= ? AND total_price < ?"
                c = conn.execute(
                    f"SELECT COUNT(*) FROM {CLEAN_TABLE} {extra}",
                    params + [lo, hi],
                ).fetchone()[0]
                hist_data.append({"label": label, "count": c})

            # 3. 房型佔比
            by_type = [
                dict(r)
                for r in conn.execute(
                    f"""
                    SELECT house_type AS label, COUNT(*) AS count
                    FROM {CLEAN_TABLE}
                    {where_sql}
                    GROUP BY house_type
                    ORDER BY count DESC
                    """,
                    params,
                ).fetchall()
            ]

            # 4. 屋齡 vs 單價散佈圖（抽樣最多 350 點確保流暢）
            extra_sc = (
                f"{where_sql} {'AND' if where_sql else 'WHERE'} "
                "age IS NOT NULL AND age BETWEEN 0 AND 65 "
                "AND unit_price IS NOT NULL AND unit_price BETWEEN 5 AND 100"
            )
            scatter_all = conn.execute(
                f"SELECT age, unit_price, district, house_type, title FROM {CLEAN_TABLE} {extra_sc}",
                params,
            ).fetchall()
            step = max(1, len(scatter_all) // 350)
            scatter = [
                {
                    "x": r["age"],
                    "y": r["unit_price"],
                    "label": f"{r['district']}・{r['house_type']}｜{r['title'][:16]}",
                }
                for r in scatter_all[::step][:350]
            ]

            # 5. 總覽 KPI
            kpi = conn.execute(
                f"""
                SELECT
                    COUNT(*) AS count,
                    ROUND(AVG(CASE WHEN unit_price BETWEEN 5 AND 180 THEN unit_price END), 2) AS avg_unit,
                    ROUND(AVG(CASE WHEN total_price BETWEEN 50 AND 30000 THEN total_price END), 0) AS avg_total,
                    ROUND(AVG(CASE WHEN age BETWEEN 0 AND 80 THEN age END), 1) AS avg_age
                FROM {CLEAN_TABLE}
                {where_sql}
                """,
                params,
            ).fetchone()

        return {
            "by_district": by_district,
            "price_hist": hist_data,
            "by_type": by_type,
            "scatter": scatter,
            "kpi": dict(kpi) if kpi else {},
        }
