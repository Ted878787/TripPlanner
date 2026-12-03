# 景點種子資料 v1

`poi-seed-v1.json`：60 筆，大阪／京都／東京各 20 筆，`source = pm-seed-v1`。人工整理，**沒有呼叫任何外部 API**。

這份資料是排程的輸入，不是展示用的範例：`district` 與 `priority` 直接影響「同區集中」與 relaxed 模式的丟點順序。

## 1. 需要 migration 002

`place` 目前只有 city／name／lat／lon／suggested_stay_minutes／opening_hours／source／source_id，缺排程需要的兩個欄位：

```sql
ALTER TABLE place
    ADD COLUMN district text,
    ADD COLUMN priority smallint NOT NULL DEFAULT 2
        CHECK (priority BETWEEN 1 AND 3);
```

- `district`：一日區，排程分群的依據。目前表是空的，可以直接 `NOT NULL`；由 DBA 決定。
- `priority`：1 必去、2 推薦、3 有餘裕再去。`relaxed` 模式先丟 3、再丟 2，1 不動。

在這兩個欄位進 DB 之前，匯入腳本無法完整還原這份資料。

## 2. 欄位對應（JSON → `place`）

| JSON | DB | 說明 |
|---|---|---|
| `sourceId` | `source_id` | 固定搭配 `source = 'pm-seed-v1'` |
| `city` | `city` | 中文城市名：大阪／京都／東京 |
| `district` | `district` | 一日區，見下表 |
| `name` | `name` | 中文名 |
| `lat` / `lon` | `lat` / `lon` | WGS84，近似值 |
| `suggestedStayMinutes` | `suggested_stay_minutes` | 建議停留分鐘 |
| `priority` | `priority` | 1–3 |
| `openingHours` | `opening_hours` | jsonb，形狀見下 |

## 3. `opening_hours` 形狀（v1）

```json
{
  "tz": "Asia/Tokyo",
  "allDay": false,
  "open": "09:00",
  "close": "17:00",
  "closedWeekdays": ["mon"],
  "closedDates": ["12-28", "01-01"],
  "note": "最後入場 16:30"
}
```

- `allDay: true` 時 `open` / `close` 為 `null`，代表 00:00–24:00。
- `closedWeekdays` 用 `mon`–`sun`；`closedDates` 用 `MM-DD`（年末年始等）。
- v1 假設同一個景點每天營業時間相同。遇到季節性差異，取最保守的時段，並寫在 `note`；之後再加 `weeklyOverrides`，不要現在做。
- `note` 只給人看，排程不要解析它。

## 4. 匯入規則

1. 以 `(source, source_id)` upsert，重跑不新增、不重複。
2. 只更新欄位，不刪除。種子檔沒有的景點不要動，避免刪到使用者自己建的。
3. 匯入是離線批次，執行時不打 Nominatim／Overpass。
4. `district` 不要事後從座標推算，直接照資料寫入；座標只用來算距離。

## 5. 覆蓋範圍

| 城市 | 一日區 | 點數 |
|---|---|---|
| 大阪 | 北・大阪城 | 7 |
| 大阪 | 天王寺・新世界 | 6 |
| 大阪 | 灣區・萬博 | 4 |
| 大阪 | 南・難波 | 3 |
| 京都 | 東山 | 10 |
| 京都 | 京都站・四条 | 4 |
| 京都 | 嵐山 | 3 |
| 京都 | 金閣・下鴨 | 2 |
| 京都 | 伏見 | 1 |
| 東京 | 下町（淺草・上野） | 7 |
| 東京 | 西區（澀谷・六本木） | 5 |
| 東京 | 都心（銀座・丸之內） | 4 |
| 東京 | 新宿 | 2 |
| 東京 | 灣岸（台場・豐洲） | 2 |

一天 3–5 個點，每區至少 2–3 個才排得滿；目前東京新宿、灣岸與京都伏見偏薄，是下一輪優先補的地方。

## 6. 資料品質（要說清楚）

- **座標誤差約 200–300 公尺**，夠分區與估移動時間，不夠導航。核對後應把誤差降到 50 公尺內。
- **營業時間是常見時段**，會隨季節、活動、整修變動。錯了會排出「到場才發現關門」的行程，比排得不好更傷。
- 沒有收錄餐廳與住宿；餐飲由排程以時段處理，不指定店家。
- 沒有 `verified` 欄位；如果要在 DB 記錄核對狀態，另外加，不要塞進 `opening_hours`。

## 7. 範圍決定

先交 60 筆、每城 20 筆，不是原本說的每城 100 筆。理由：

1. W1 只需要能跑通匯入、CRUD 與前端清單，60 筆足夠，且品質可控。
2. 一天 3–5 個點、一趟 3–5 天，實際只會用到 15–25 個點；先有 60 筆可選，比 300 筆錯誤資料有用。
3. 擴到 100 筆的重點是補各區第 3–8 名與雨天備案，屬於 W2 的內容工作，不該擋 W1。

驗收測資建議：大阪 `osa-001`–`osa-015` 取 15 個 priority 1–2 的點排 3 天。
