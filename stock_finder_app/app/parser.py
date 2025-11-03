
from __future__ import annotations
import re
import pandas as pd
from typing import Optional, Tuple, Dict
from .city_map import CITY_CODE_MAP

OUTLET_ANY_RE = re.compile(r"SMSG_([А-Я]{3})_([A-ZА-Я0-9 _\-]+)")
ARTICLE_HEADER_CANDIDATES = {"артикул", "sku", "код", "код товара", "модель", "model",
                             "товар", "наименование", "product", "item"}
ARTICLE_VALUE_RE = re.compile(r"[A-ZА-Я0-9][A-ZА-Я0-9_\-\/]{3,}")

def _normalize(s: Optional[object]) -> str:
    try:
        return str("" if s is None else s).strip().lower()
    except Exception:
        return ""

def _looks_like_article(value: object) -> bool:
    v = _normalize(value).upper()
    if not v or v.isdigit():
        return False
    if len(v) > 60:
        return False
    return bool(ARTICLE_VALUE_RE.search(v))

def detect_headers(df: pd.DataFrame):
    rows_to_scan = min(160, len(df))
    first_hit_row_per_col = {}
    for r in range(rows_to_scan):
        row = df.iloc[r]
        for c, raw in enumerate(row):
            text = str(raw).replace("\n", " ").strip()
            m = OUTLET_ANY_RE.search(text)
            if m and c not in first_hit_row_per_col:
                first_hit_row_per_col[c] = r

    if not first_hit_row_per_col:
        raise RuntimeError("Не нашёл ни одной ячейки с 'SMSG_'. Проверь структуру листа/gid.")

    header_row = min(first_hit_row_per_col.values())

    outlets_map = {}
    for c, r in first_hit_row_per_col.items():
        text = str(df.iat[r, c]).replace("\n", " ").strip()
        m = OUTLET_ANY_RE.search(text)
        if not m:
            continue
        city_code, store_raw = m.groups()
        city = CITY_CODE_MAP.get(city_code, city_code)
        store_name = store_raw.replace("_", " ").strip()
        outlets_map[c] = (city_code, city, store_name)

    if not outlets_map:
        raise RuntimeError("Не собрал список магазинов (нет вхождений 'SMSG_XXX_...').")

    article_col = None
    scan_rows = min(header_row + 5, len(df))
    for rr in range(scan_rows):
        for c, val in enumerate(df.iloc[rr]):
            if _normalize(val) in ARTICLE_HEADER_CANDIDATES:
                article_col = c
                break
        if article_col is not None:
            break

    if article_col is None:
        data = df.iloc[header_row + 1 : header_row + 200]
        best_c, best_score = None, -1
        for c in range(len(df.columns)):
            col = data.iloc[:, c]
            score = sum(1 for v in col if _looks_like_article(v))
            if score > best_score:
                best_score = score
                best_c = c
        if best_c is None or best_score <= 0:
            raise RuntimeError("Не нашёл столбец 'Артикул' (и эвристика не помогла).")
        article_col = best_c

    return article_col, header_row, outlets_map

def find_stock(df: pd.DataFrame, article: str, city_filter: Optional[str] = None):
    article_col, header_row, outlets_map = detect_headers(df)
    data = df.iloc[header_row + 1:].reset_index(drop=True)

    art_norm = _normalize(article)
    mask = data[article_col].astype(str).str.strip().str.lower() == art_norm
    rows = data[mask]
    if rows.empty:
        return []

    row = rows.iloc[0]
    city_filter_norm = _normalize(city_filter) if city_filter else None

    result = []
    for c, (city_code, city, store_name) in outlets_map.items():
        raw_val = row.get(c, "")
        s = "" if raw_val is None else str(raw_val)
        s = s.strip() if hasattr(s, "strip") else str(s)
        try:
            n = int(float(s.replace(",", ".")))  # 1, 2, 3, 1.0
        except Exception:
            n = 0
        if n > 0:
            if city_filter_norm:
                if (city_filter_norm not in _normalize(city)
                        and city_filter_norm != _normalize(city_code)):
                    continue
            result.append((city, store_name, n))
    result.sort(key=lambda x: (x[0], x[1]))
    return result
