# ADR-0002：資料模型與 migration 策略

- 狀態：已接受
- 日期：2026-12-02
- 決策者：資深 DBA、資深後端工程師

## 背景

「換天、換順序、鎖定重排」需要穩定的排序狀態；景點會從外部來源重複匯入；三人以下團隊沒有餘裕維護完整的 down migration。

## 決策

四張表：

- `trip`：一趟旅行，含日期區間、節奏與 `version`（樂觀鎖）。
- `trip_day`：每天一列，含日期、起訖時間；`UNIQUE (trip_id, day_date)`。
- `place`：城市景點庫，與 trip 解耦；`UNIQUE (source, source_id)` 只在兩者非 NULL 時生效。
- `day_item`：行程中的一個點，含 `seq`、`locked`、預估起訖；`UNIQUE (day_id, seq)`。

migration 採 forward-only + expand/contract：

- 只新增、不改已合併的 migration。
- 破壞性變更分兩步：先 expand（新增欄位／表），部署新程式，再 contract（移除舊結構）。
- 回滾＝部署前一版程式，不執行 down migration。

## 補充：migration 002（W1）

001 已合併，依 forward-only 不改它，修正放在 002：

- `trip_day` 加 `UNIQUE (id, trip_id)`，`day_item` 改用複合 FK `(day_id, trip_id)`，資料庫自己保證「行程項目屬於該天所屬的團」。
- `day_item` 的 `UNIQUE (day_id, seq)` 改為 `DEFERRABLE INITIALLY IMMEDIATE`；同日重排在同交易內 `SET CONSTRAINTS day_item_day_seq_uniq DEFERRED` 後整批重編。
- `place` 新增 `district`（同區分群）與 `priority`（1 必去、2 推薦、3 可放），並為 `lat`/`lon` 加「同時有值或同時為空」與範圍檢查。
- `opening_hours` 保留 jsonb，形狀定為 `{tz, allDay, open, close, closedWeekdays, closedDates, note}`（見 `db/seed/README.md`），DB 只檢查結構與必備鍵，值由匯入腳本驗證。不另開平面欄位，避免兩個真相。
- 套用方式：`db/scripts/migrate.sh`，版本記錄在 `schema_migrations`；已套用檔案的 checksum 不符即中止。

## 後果

- 重排是冪等的：只要 `seq` 穩定，前端與後端可以重算而不產生重複或空洞。
- 外部景點重跑匯入不會產生兩份。
- 資料轉換類變更需要兩個版本完成，較慢但安全。

## 替代方案

- 只靠 `created_at` 排序：重排後順序不穩定，否決。
- 每個 migration 都寫 down：drop column 與資料轉換沒有安全的反向操作，否決。
