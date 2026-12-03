"""import_poi 的純邏輯測試；不需要資料庫。

執行：python3 -m unittest discover -s db/scripts -p 'test_*.py'
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from import_poi import normalize_seed


def place(**overrides) -> dict:
    base = {
        "sourceId": "osa-001",
        "city": "大阪",
        "district": "北・大阪城",
        "name": "大阪城天守閣",
        "lat": 34.6873,
        "lon": 135.5262,
        "suggestedStayMinutes": 90,
        "priority": 1,
        "openingHours": {
            "tz": "Asia/Tokyo",
            "allDay": False,
            "open": "09:00",
            "close": "17:00",
            "closedWeekdays": [],
            "closedDates": ["12-28", "01-01"],
            "note": "最後入場 16:30",
        },
    }
    base.update(overrides)
    return base


def seed(places: list[dict]) -> dict:
    return {"source": "pm-seed-v1", "places": places}


class OpeningHoursTest(unittest.TestCase):
    def test_all_day_clears_open_and_close(self) -> None:
        result = normalize_seed(
            seed([place(openingHours={"allDay": True, "open": None, "close": None})])
        )
        self.assertEqual(result.errors, [])
        hours = json.loads(result.rows[0]["opening_hours"])
        self.assertTrue(hours["allDay"])
        self.assertIsNone(hours["open"])
        self.assertEqual(hours["closedWeekdays"], [])

    def test_all_day_with_open_time_is_error(self) -> None:
        result = normalize_seed(seed([place(openingHours={"allDay": True, "open": "09:00"})]))
        self.assertEqual(result.rows, [])
        self.assertTrue(any("allDay" in e for e in result.errors))

    def test_close_24_00_is_allowed(self) -> None:
        result = normalize_seed(
            seed([place(openingHours={"allDay": False, "open": "00:00", "close": "24:00"})])
        )
        self.assertEqual(result.errors, [])
        self.assertEqual(json.loads(result.rows[0]["opening_hours"])["close"], "24:00")

    def test_bad_weekday_is_error(self) -> None:
        result = normalize_seed(
            seed([place(openingHours={"allDay": False, "closedWeekdays": ["Monday"]})])
        )
        self.assertTrue(any("mon–sun" in e for e in result.errors))

    def test_bad_closed_date_is_error(self) -> None:
        result = normalize_seed(
            seed([place(openingHours={"allDay": False, "closedDates": ["2026/12/28"]})])
        )
        self.assertTrue(any("MM-DD" in e for e in result.errors))

    def test_weekdays_canonicalized(self) -> None:
        result = normalize_seed(
            seed(
                [
                    place(
                        openingHours={
                            "allDay": False,
                            "open": "09:00",
                            "close": "17:00",
                            "closedWeekdays": ["MON", "fri", "mon"],
                            "closedDates": [],
                        }
                    )
                ]
            )
        )
        self.assertEqual(json.loads(result.rows[0]["opening_hours"])["closedWeekdays"], ["fri", "mon"])

    def test_missing_hours_is_null_but_allowed(self) -> None:
        result = normalize_seed(seed([place(openingHours=None)]))
        self.assertEqual(result.errors, [])
        self.assertIsNone(result.rows[0]["opening_hours"])


class ValidationTest(unittest.TestCase):
    def test_duplicate_source_id_is_error(self) -> None:
        result = normalize_seed(seed([place(), place(name="複本")]))
        self.assertEqual(len(result.rows), 1)
        self.assertTrue(any("sourceId 重複" in e for e in result.errors))

    def test_missing_district_is_error(self) -> None:
        result = normalize_seed(seed([place(district=None)]))
        self.assertEqual(result.rows, [])
        self.assertTrue(any("district" in e for e in result.errors))

    def test_bad_priority_is_error(self) -> None:
        result = normalize_seed(seed([place(priority=5)]))
        self.assertTrue(any("priority" in e for e in result.errors))

    def test_bad_stay_minutes_is_error(self) -> None:
        result = normalize_seed(seed([place(suggestedStayMinutes=0)]))
        self.assertTrue(any("suggestedStayMinutes" in e for e in result.errors))

    def test_non_numeric_coordinate_is_error(self) -> None:
        result = normalize_seed(seed([place(lat="34.6")]))
        self.assertEqual(result.rows, [])
        self.assertTrue(any("座標應為數字" in e for e in result.errors))

    def test_missing_coordinates_only_warns(self) -> None:
        result = normalize_seed(seed([place(lat=None, lon=None)]))
        self.assertEqual(result.errors, [])
        self.assertEqual(len(result.rows), 1)
        self.assertTrue(any("缺座標" in w for w in result.warnings))

    def test_source_mismatch_warns(self) -> None:
        doc = seed([place()])
        doc["source"] = "something-else"
        result = normalize_seed(doc)
        self.assertTrue(any("source" in w for w in result.warnings))
        self.assertEqual(result.rows[0]["source"], "pm-seed-v1")


class MappingTest(unittest.TestCase):
    def test_seed_fields_map_to_columns(self) -> None:
        row = normalize_seed(seed([place()])).rows[0]
        self.assertEqual(row["city"], "大阪")
        self.assertEqual(row["district"], "北・大阪城")
        self.assertEqual(row["priority"], 1)
        self.assertEqual(row["suggested_stay_minutes"], 90)
        self.assertEqual(row["lat"], 34.6873)
        self.assertEqual(row["source"], "pm-seed-v1")
        self.assertEqual(row["source_id"], "osa-001")
        hours = json.loads(row["opening_hours"])
        self.assertEqual(hours["tz"], "Asia/Tokyo")
        self.assertEqual(hours["closedDates"], ["01-01", "12-28"])

    def test_repo_seed_file_is_valid(self) -> None:
        path = Path(__file__).resolve().parents[1] / "seed" / "poi-seed-v1.json"
        if not path.exists():
            self.skipTest(f"找不到 {path}")
        result = normalize_seed(json.loads(path.read_text(encoding="utf-8")))
        self.assertEqual(result.errors, [])
        self.assertEqual(len(result.rows), 60)


if __name__ == "__main__":
    unittest.main()
