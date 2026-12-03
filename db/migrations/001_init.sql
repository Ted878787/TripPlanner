-- 001_init.sql
-- 由 db/run-migrations.sh 在單一交易內套用；檔案本身不寫 BEGIN/COMMIT。

CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- pg_stat_statements 由 compose 的 shared_preload_libraries 載入；
-- 若本機 PostgreSQL 沒有這個 extension，略過而不是讓 migration 失敗。
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_available_extensions WHERE name = 'pg_stat_statements') THEN
        CREATE EXTENSION IF NOT EXISTS pg_stat_statements;
    END IF;
END
$$;

CREATE TABLE trip (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name        text NOT NULL,
    start_date  date NOT NULL,
    end_date    date NOT NULL,
    pace        text NOT NULL DEFAULT 'medium'
                CHECK (pace IN ('relaxed', 'medium', 'packed')),
    version     integer NOT NULL DEFAULT 1 CHECK (version >= 1),
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now(),
    CHECK (end_date >= start_date)
);

CREATE TABLE trip_day (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    trip_id     uuid NOT NULL REFERENCES trip (id) ON DELETE CASCADE,
    day_date    date NOT NULL,
    start_time  time NOT NULL DEFAULT '09:00',
    end_time    time NOT NULL DEFAULT '20:00',
    UNIQUE (trip_id, day_date),
    -- 供 day_item 的複合外鍵引用，確保 day_item.trip_id 與 day_id 屬於同一趟行程。
    UNIQUE (id, trip_id)
);

CREATE TABLE place (
    id                     uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    city                   text NOT NULL,
    district               text,
    name                   text NOT NULL,
    lat                    double precision,
    lon                    double precision,
    suggested_stay_minutes integer NOT NULL DEFAULT 60
                           CHECK (suggested_stay_minutes > 0),
    priority               smallint NOT NULL DEFAULT 2
                           CHECK (priority BETWEEN 1 AND 3),
    opening_hours          jsonb,
    source                 text,
    source_id              text,
    archived               boolean NOT NULL DEFAULT false,
    created_at             timestamptz NOT NULL DEFAULT now(),
    updated_at             timestamptz NOT NULL DEFAULT now()
);

-- 同一來源的景點只匯入一次；手動建立的景點 source 可為 NULL。
CREATE UNIQUE INDEX place_source_uniq
    ON place (source, source_id)
    WHERE source IS NOT NULL AND source_id IS NOT NULL;

CREATE INDEX place_city_district_idx ON place (city, district);
CREATE INDEX place_name_trgm_idx ON place USING gin (name gin_trgm_ops);

CREATE TABLE day_item (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    trip_id       uuid NOT NULL,
    day_id        uuid NOT NULL,
    place_id      uuid NOT NULL REFERENCES place (id) ON DELETE RESTRICT,
    seq           integer NOT NULL CHECK (seq >= 0),
    locked        boolean NOT NULL DEFAULT false,
    planned_start time,
    planned_end   time,
    -- 同一交易內整批重排時，先 SET CONSTRAINTS day_item_day_seq_uniq DEFERRED。
    CONSTRAINT day_item_day_seq_uniq UNIQUE (day_id, seq)
        DEFERRABLE INITIALLY IMMEDIATE,
    CONSTRAINT day_item_day_trip_fk
        FOREIGN KEY (day_id, trip_id)
        REFERENCES trip_day (id, trip_id)
        ON DELETE CASCADE,
    CHECK (planned_end IS NULL OR planned_start IS NOT NULL),
    CHECK (planned_end IS NULL OR planned_end >= planned_start)
);

CREATE INDEX day_item_trip_idx ON day_item (trip_id);
CREATE INDEX day_item_place_idx ON day_item (place_id);
