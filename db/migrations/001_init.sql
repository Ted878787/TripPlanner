BEGIN;

CREATE EXTENSION IF NOT EXISTS pg_trgm;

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
    UNIQUE (trip_id, day_date)
);

CREATE TABLE place (
    id                     uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    city                   text NOT NULL,
    name                   text NOT NULL,
    lat                    double precision,
    lon                    double precision,
    suggested_stay_minutes integer NOT NULL DEFAULT 60
                           CHECK (suggested_stay_minutes > 0),
    opening_hours          jsonb,
    source                 text,
    source_id              text,
    created_at             timestamptz NOT NULL DEFAULT now()
);

-- 同一來源的景點只匯入一次；手動建立的景點 source 可為 NULL。
CREATE UNIQUE INDEX place_source_uniq
    ON place (source, source_id)
    WHERE source IS NOT NULL AND source_id IS NOT NULL;

CREATE INDEX place_city_name_idx ON place (city, name);
CREATE INDEX place_name_trgm_idx ON place USING gin (name gin_trgm_ops);

CREATE TABLE day_item (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    trip_id       uuid NOT NULL REFERENCES trip (id) ON DELETE CASCADE,
    day_id        uuid NOT NULL REFERENCES trip_day (id) ON DELETE CASCADE,
    place_id      uuid NOT NULL REFERENCES place (id) ON DELETE RESTRICT,
    seq           integer NOT NULL CHECK (seq >= 0),
    locked        boolean NOT NULL DEFAULT false,
    planned_start time,
    planned_end   time,
    UNIQUE (day_id, seq),
    CHECK (planned_end IS NULL OR planned_start IS NOT NULL),
    CHECK (planned_end IS NULL OR planned_end >= planned_start)
);

CREATE INDEX day_item_trip_idx ON day_item (trip_id);
CREATE INDEX day_item_place_idx ON day_item (place_id);

COMMIT;
