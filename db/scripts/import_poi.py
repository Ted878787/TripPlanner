#!/usr/bin/env python3
"""把 PM 的 POI 種子（db/seed/poi-seed-v1.json）匯入 place；可重跑、去重。

去重鍵：place(source, source_id) 的部分唯一索引（001 建立）。
本檔寫入 source='pm-seed-v1'、source_id=種子 sourceId，因此重跑只會更新同一列，
不會刪除種子檔以外的景點。

用法：
    python3 db/scripts/import_poi.py db/seed/poi-seed-v1.json --check     # 只驗證
    python3 db/scripts/import_poi.py db/seed/poi-seed-v1.json --dry-run   # 驗證＋預覽
    DATABASE_URL=postgresql://... python3 db/scripts/import_poi.py db/seed/poi-seed-v1.json

相依：寫入時需要 psycopg 3（pip install "psycopg[binary]"）；--check/--dry-run 只用標準庫。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SOURCE = "pm-seed-v1"

TIME_RE = re.compile(r"^([01][0-9]|2[0-3]):([0-5][0-9])$")
CLOSED_DATE_RE = re.compile(r"^([0-9]{2}-[0-9]{2}|[0-9]{4}-[0-9]{2}-[0-9]{2})$")
WEEKDAYS = {name: name for name in ("mon", "tue", "wed", "thu", "fri", "sat", "sun")}


@dataclass
class ImportResult:
    rows: list[dict[str, Any]] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _normalize_hours(raw: Any, where: str, errors: list[str]) -> dict[str, Any] | None:
    """驗證並正規化 openingHours；形狀見 db/seed/README.md。"""
    if raw is None:
        return None
    if not isinstance(raw, dict):
        errors.append(f"{where}.openingHours: 應為物件")
        return None

    all_day = raw.get("allDay")
    if not isinstance(all_day, bool):
        errors.append(f"{where}.openingHours.allDay: 應為 true/false")
        return None

    open_time = raw.get("open")
    close_time = raw.get("close")
    if all_day:
        if open_time is not None or close_time is not None:
            errors.append(f"{where}.openingHours: allDay=true 時 open/close 應為 null")
        open_time = close_time = None
    else:
        if not isinstance(open_time, str) or not TIME_RE.match(open_time):
            errors.append(f"{where}.openingHours.open: 應為 HH:MM，得到 {open_time!r}")
        if close_time != "24:00" and (
            not isinstance(close_time, str) or not TIME_RE.match(close_time)
        ):
            errors.append(f"{where}.openingHours.close: 應為 HH:MM 或 24:00，得到 {close_time!r}")

    weekdays_raw = raw.get("closedWeekdays", [])
    closed_weekdays: list[str] = []
    if not isinstance(weekdays_raw, list):
        errors.append(f"{where}.openingHours.closedWeekdays: 應為陣列")
    else:
        for item in weekdays_raw:
            key = item.strip().lower() if isinstance(item, str) else None
            if key not in WEEKDAYS:
                errors.append(f"{where}.openingHours.closedWeekdays: {item!r} 不是 mon–sun")
                continue
            closed_weekdays.append(key)

    dates_raw = raw.get("closedDates", [])
    closed_dates: list[str] = []
    if not isinstance(dates_raw, list):
        errors.append(f"{where}.openingHours.closedDates: 應為陣列")
    else:
        for item in dates_raw:
            if not isinstance(item, str) or not CLOSED_DATE_RE.match(item):
                errors.append(
                    f"{where}.openingHours.closedDates: {item!r} 不是 MM-DD 或 YYYY-MM-DD"
                )
                continue
            closed_dates.append(item)

    tz = raw.get("tz")
    if tz is not None and not isinstance(tz, str):
        errors.append(f"{where}.openingHours.tz: 應為字串")
    note = raw.get("note")
    if note is not None and not isinstance(note, str):
        errors.append(f"{where}.openingHours.note: 應為字串")

    return {
        "tz": tz,
        "allDay": all_day,
        "open": open_time,
        "close": close_time,
        "closedWeekdays": sorted(set(closed_weekdays)),
        "closedDates": sorted(set(closed_dates)),
        "note": note,
    }


def _require(raw: dict[str, Any], key: str, where: str, errors: list[str]) -> Any:
    value = raw.get(key)
    if value is None or value == "":
        errors.append(f"{where}: 缺少必要欄位 {key}")
        return None
    return value


def normalize_seed(doc: dict[str, Any]) -> ImportResult:
    """把種子文件轉成 place 的欄位；不碰資料庫，方便測試。"""
    result = ImportResult()

    declared_source = doc.get("source")
    if declared_source is not None and declared_source != SOURCE:
        result.warnings.append(
            f"source: 文件宣告 {declared_source!r}，本腳本固定寫入 {SOURCE!r} 以維持去重鍵"
        )

    places = doc.get("places")
    if not isinstance(places, list) or not places:
        result.errors.append("places: 缺少景點清單")
        return result

    seen_ids: set[str] = set()
    for index, raw in enumerate(places):
        errors_before = len(result.errors)
        where = f"places[{index}]"
        if not isinstance(raw, dict):
            result.errors.append(f"{where}: 應為物件")
            continue

        source_id = _require(raw, "sourceId", where, result.errors)
        if source_id is not None:
            where = f"places[{index}] ({source_id})"
            if source_id in seen_ids:
                result.errors.append(f"{where}: sourceId 重複，同一檔案內不可有兩筆")
                continue
            seen_ids.add(source_id)

        city = _require(raw, "city", where, result.errors)
        name = _require(raw, "name", where, result.errors)
        district = _require(raw, "district", where, result.errors)

        suggested_stay = raw.get("suggestedStayMinutes")
        if not isinstance(suggested_stay, int) or isinstance(suggested_stay, bool) or suggested_stay <= 0:
            result.errors.append(
                f"{where}.suggestedStayMinutes: 應為正整數，得到 {suggested_stay!r}"
            )

        priority = raw.get("priority")
        if priority not in (1, 2, 3):
            result.errors.append(f"{where}.priority: 應為 1–3，得到 {priority!r}")

        lat = raw.get("lat")
        lon = raw.get("lon")
        if lat is None or lon is None:
            result.warnings.append(f"{where}: 缺座標，排程無法估距離")
        elif (
            isinstance(lat, bool)
            or isinstance(lon, bool)
            or not isinstance(lat, (int, float))
            or not isinstance(lon, (int, float))
        ):
            result.errors.append(f"{where}: 座標應為數字，得到 lat={lat!r} lon={lon!r}")
        elif not (-90 <= lat <= 90 and -180 <= lon <= 180):
            result.errors.append(f"{where}: 座標超出範圍 lat={lat} lon={lon}")

        hours = _normalize_hours(raw.get("openingHours"), where, result.errors)

        if len(result.errors) > errors_before:
            continue

        result.rows.append(
            {
                "city": city,
                "name": name,
                "district": district,
                "priority": priority,
                "lat": lat,
                "lon": lon,
                "suggested_stay_minutes": suggested_stay,
                "opening_hours": json.dumps(hours, ensure_ascii=False) if hours else None,
                "source": SOURCE,
                "source_id": str(source_id),
            }
        )

    return result


UPSERT_SQL = """
INSERT INTO place (
    city, name, district, priority, lat, lon,
    suggested_stay_minutes, opening_hours, source, source_id
) VALUES (
    %(city)s, %(name)s, %(district)s, %(priority)s, %(lat)s, %(lon)s,
    %(suggested_stay_minutes)s, %(opening_hours)s::jsonb, %(source)s, %(source_id)s
)
ON CONFLICT (source, source_id) WHERE source IS NOT NULL AND source_id IS NOT NULL
DO UPDATE SET
    city = EXCLUDED.city,
    name = EXCLUDED.name,
    district = EXCLUDED.district,
    priority = EXCLUDED.priority,
    lat = EXCLUDED.lat,
    lon = EXCLUDED.lon,
    suggested_stay_minutes = EXCLUDED.suggested_stay_minutes,
    opening_hours = EXCLUDED.opening_hours
RETURNING (xmax = 0) AS inserted
"""


def upsert(rows: list[dict[str, Any]], dsn: str) -> tuple[int, int]:
    try:
        import psycopg
    except ImportError:  # pragma: no cover - 只在實際寫入時發生
        raise SystemExit(
            '需要 psycopg 3：pip install "psycopg[binary]"\n'
            "或先跑 --check / --dry-run 驗證資料。"
        )

    inserted = updated = 0
    with psycopg.connect(dsn) as conn, conn.cursor() as cur:
        for row in rows:
            cur.execute(UPSERT_SQL, row)
            if cur.fetchone()[0]:
                inserted += 1
            else:
                updated += 1
    return inserted, updated


def summarize(result: ImportResult) -> str:
    by_city: dict[str, int] = {}
    by_priority: dict[int, int] = {}
    for row in result.rows:
        by_city[row["city"]] = by_city.get(row["city"], 0) + 1
        by_priority[row["priority"]] = by_priority.get(row["priority"], 0) + 1
    missing_coords = sum(1 for r in result.rows if r["lat"] is None)
    no_hours = sum(1 for r in result.rows if r["opening_hours"] is None)
    lines = [
        f"景點 {len(result.rows)} 筆；城市 {by_city}；優先級 {dict(sorted(by_priority.items()))}",
        f"缺座標 {missing_coords} 筆；無營業時間 {no_hours} 筆（出發前仍需人工核對）",
    ]
    if result.warnings:
        lines.append(f"警告 {len(result.warnings)} 筆：")
        lines.extend(f"  - {w}" for w in result.warnings[:10])
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="匯入 POI 種子到 place（可重跑）")
    parser.add_argument("seed", type=Path, help="種子 JSON 路徑")
    parser.add_argument("--check", action="store_true", help="只驗證，不連資料庫")
    parser.add_argument("--dry-run", action="store_true", help="驗證並預覽，不寫入")
    parser.add_argument("--dsn", default=None, help="PostgreSQL 連線字串，預設讀 DATABASE_URL")
    args = parser.parse_args(argv)

    doc = json.loads(args.seed.read_text(encoding="utf-8"))
    result = normalize_seed(doc)

    if result.errors:
        print(f"驗證失敗，{len(result.errors)} 個錯誤，未寫入：", file=sys.stderr)
        for error in result.errors[:20]:
            print(f"  - {error}", file=sys.stderr)
        return 1

    print(summarize(result))
    if args.check or args.dry_run:
        print("（未寫入：--check/--dry-run）")
        return 0

    dsn = args.dsn or os.environ.get("DATABASE_URL")
    if not dsn:
        print("缺少 DATABASE_URL 或 --dsn", file=sys.stderr)
        return 2

    inserted, updated = upsert(result.rows, dsn)
    print(f"完成：新增 {inserted}、更新 {updated}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
