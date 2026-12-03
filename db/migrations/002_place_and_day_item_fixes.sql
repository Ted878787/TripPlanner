-- 002：W1 前向修正 —— day_item 一致性、可延遲 seq、place 排程欄位
--
-- 為什麼是 002 而不是改 001：001 已合併到 main，ADR-0002 規定已合併的
-- migration 不改。本檔只做 expand（新增欄位與約束）與必要的約束替換，
-- 不動既有資料；目前尚無正式資料，故可直接替換約束。
--
-- 每個 migration 自帶交易，migrate.sh 依檔名順序套用。

BEGIN;

-- ---------------------------------------------------------------------------
-- 1. day_item 的 trip 與 day 不可互相矛盾
--    001 的 trip_id 與 day_id 是兩個獨立 FK，可以寫出「A 團的 trip_id
--    配 B 團的 day_id」。改成複合 FK，讓資料庫自己保證同團。
-- ---------------------------------------------------------------------------
ALTER TABLE trip_day
    ADD CONSTRAINT trip_day_id_trip_uniq UNIQUE (id, trip_id);

ALTER TABLE day_item DROP CONSTRAINT day_item_trip_id_fkey;

ALTER TABLE day_item
    ADD CONSTRAINT day_item_day_trip_fkey
    FOREIGN KEY (day_id, trip_id) REFERENCES trip_day (id, trip_id)
    ON DELETE CASCADE;

-- ---------------------------------------------------------------------------
-- 2. seq 在同一交易內可整批重編
--    W3 的「同日換順序」是 1↔2 互換；不可延遲的唯一鍵會在單一 UPDATE
--    中途就撞鍵。改成 DEFERRABLE INITIALLY IMMEDIATE：平時立即檢查，
--    重排交易內用 SET CONSTRAINTS day_item_day_seq_uniq DEFERRED 延到 COMMIT。
-- ---------------------------------------------------------------------------
ALTER TABLE day_item DROP CONSTRAINT day_item_day_id_seq_key;

ALTER TABLE day_item
    ADD CONSTRAINT day_item_day_seq_uniq UNIQUE (day_id, seq)
    DEFERRABLE INITIALLY IMMEDIATE;

-- ---------------------------------------------------------------------------
-- 3. place：排程需要的分區與優先級
--    district 是「同區集中」的分群依據；priority 1 必去、2 推薦、
--    3 有餘裕再去。兩者都由資料提供，不從座標反推。
-- ---------------------------------------------------------------------------
ALTER TABLE place
    ADD COLUMN district  text,
    ADD COLUMN priority  smallint CHECK (priority BETWEEN 1 AND 3),
    ADD COLUMN city_code text;

-- 經緯度要嘛都有、要嘛都沒有；排程算距離時不該遇到半套座標。
ALTER TABLE place
    ADD CONSTRAINT place_latlon_pair CHECK ((lat IS NULL) = (lon IS NULL)),
    ADD CONSTRAINT place_lat_range  CHECK (lat IS NULL OR lat BETWEEN -90 AND 90),
    ADD CONSTRAINT place_lon_range  CHECK (lon IS NULL OR lon BETWEEN -180 AND 180);

-- opening_hours 形狀見 db/seed/README.md：
--   {tz, allDay, open, close, closedWeekdays, closedDates, note}
-- 只檢查結構與必備鍵；值的合法性由匯入腳本驗證（DB 不適合做完整 JSON schema）。
ALTER TABLE place
    ADD CONSTRAINT place_opening_hours_shape CHECK (
        opening_hours IS NULL OR (
            jsonb_typeof(opening_hours) = 'object'
            AND opening_hours ? 'allDay'
            AND jsonb_typeof(opening_hours -> 'closedWeekdays') = 'array'
            AND jsonb_typeof(opening_hours -> 'closedDates') = 'array'
        )
    );

CREATE INDEX place_city_district_idx ON place (city_code, district);
CREATE INDEX place_priority_idx ON place (priority) WHERE priority IS NOT NULL;

-- ---------------------------------------------------------------------------
-- 4. 監控（ADR-0005）：需要 shared_preload_libraries=pg_stat_statements。
--    若部署環境沒開 preload，這裡只警告不擋 migration，schema 仍可前進。
-- ---------------------------------------------------------------------------
DO $$
BEGIN
    CREATE EXTENSION IF NOT EXISTS pg_stat_statements;
EXCEPTION WHEN OTHERS THEN
    RAISE WARNING 'pg_stat_statements 略過：%', SQLERRM;
END
$$;

COMMIT;
