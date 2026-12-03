# ADR-0002：資料模型與 migration 策略

- 狀態：已接受
- 日期：2026-12-02
- 決策者：資深 DBA、資深後端工程師

## 背景

「換天、換順序、鎖定重排」需要穩定的排序狀態；景點會從外部來源重複匯入；三人以下團隊沒有餘裕維護完整的 down migration。

## 決策

四張表：

- `trip`：一趟旅行，含日期區間、節奏與 `version`（樂觀鎖）。
- `trip_day`：每天一列，含日期、起訖時間；`UNIQUE (trip_id, day_date)`，另有 `UNIQUE (id, trip_id)` 供複合外鍵引用。
- `place`：城市景點庫，與 trip 解耦；含 `district`、`priority`（1–3）與 `archived`；`UNIQUE (source, source_id)` 只在兩者非 NULL 時生效。
- `day_item`：行程中的一個點，含 `seq`、`locked`、預估起訖；`UNIQUE (day_id, seq)` 設為 `DEFERRABLE INITIALLY IMMEDIATE`。

一致性約束：

- `day_item (day_id, trip_id)` 以複合外鍵指向 `trip_day (id, trip_id)`，資料庫層擋掉「A 團的 trip_id 配 B 團的 day_id」。
- 整批重排時在交易內 `SET CONSTRAINTS day_item_day_seq_uniq DEFERRED`，避免中途撞唯一鍵。

migration 採 forward-only + expand/contract：

- 只新增、不改已合併的 migration。
- `db/run-migrations.sh` 依檔名順序套用，每個檔案與 `schema_migrations` 紀錄在同一個交易內完成；已套用檔案內容變動會中止。
- 破壞性變更分兩步：先 expand（新增欄位／表），部署新程式，再 contract（移除舊結構）。
- 回滾＝部署前一版程式，不執行 down migration。

## 後果

- 重排是冪等的：只要 `seq` 穩定，前端與後端可以重算而不產生重複或空洞。
- 外部景點重跑匯入不會產生兩份。
- 資料轉換類變更需要兩個版本完成，較慢但安全。

## 替代方案

- 只靠 `created_at` 排序：重排後順序不穩定，否決。
- 每個 migration 都寫 down：drop column 與資料轉換沒有安全的反向操作，否決。
