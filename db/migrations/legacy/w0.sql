-- 將 3526b98 的 initdb 結構升級成現行 001。由 runner 在同一交易記錄 001。
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM schema_migrations) OR (
        SELECT count(*) FROM pg_class
        WHERE relnamespace = 'public'::regnamespace AND relkind = 'r'
          AND relname IN ('trip', 'trip_day', 'place', 'day_item')
    ) <> 4 THEN
        RAISE EXCEPTION 'Cannot upgrade an incomplete or inconsistently tracked W0 schema'
            USING HINT = 'Compare the four TripPlanner tables and schema_migrations with the W0 initdb schema.';
    END IF;
END
$$;

LOCK TABLE trip, trip_day, place, day_item IN ACCESS EXCLUSIVE MODE;

DO $$
DECLARE
    schema_fingerprint text;
BEGIN
    -- 指紋只涵蓋四張業務表，與資料、OID、擁有者和資料庫名稱無關。
    WITH app_tables AS (
        SELECT c.oid, c.relname, c.relkind, c.relpersistence, c.relrowsecurity,
               c.relforcerowsecurity
        FROM pg_class AS c
        WHERE c.relnamespace = 'public'::regnamespace
          AND c.relname IN ('trip', 'trip_day', 'place', 'day_item')
    ), definitions AS (
        SELECT jsonb_build_array('table', t.relname, t.relkind, t.relpersistence,
                                 t.relrowsecurity, t.relforcerowsecurity) AS definition
        FROM app_tables AS t
        UNION ALL
        SELECT jsonb_build_array('column', t.relname, a.attnum, a.attname,
                                 format_type(a.atttypid, a.atttypmod), a.attnotnull,
                                 a.attcollation::regcollation::text, a.attidentity,
                                 a.attgenerated, pg_get_expr(d.adbin, d.adrelid))
        FROM app_tables AS t
        JOIN pg_attribute AS a ON a.attrelid = t.oid
        LEFT JOIN pg_attrdef AS d ON d.adrelid = t.oid AND d.adnum = a.attnum
        WHERE a.attnum > 0 AND NOT a.attisdropped
        UNION ALL
        SELECT jsonb_build_array('constraint', t.relname, c.conname, c.convalidated,
                                 pg_get_constraintdef(c.oid))
        FROM app_tables AS t
        JOIN pg_constraint AS c ON c.conrelid = t.oid
        UNION ALL
        SELECT jsonb_build_array('index', t.relname, i.indisvalid, i.indisready,
                                 pg_get_indexdef(i.indexrelid))
        FROM app_tables AS t
        JOIN pg_index AS i ON i.indrelid = t.oid
        UNION ALL
        SELECT jsonb_build_array('trigger', t.relname, pg_get_triggerdef(g.oid))
        FROM app_tables AS t
        JOIN pg_trigger AS g ON g.tgrelid = t.oid AND NOT g.tgisinternal
        UNION ALL
        SELECT jsonb_build_array('inheritance', t.relname, i.inhrelid::regclass::text,
                                 i.inhparent::regclass::text)
        FROM app_tables AS t
        JOIN pg_inherits AS i ON t.oid IN (i.inhrelid, i.inhparent)
    )
    SELECT encode(sha256(convert_to(string_agg(definition::text, E'\n'
                                               ORDER BY definition::text COLLATE "C"),
                                    'UTF8')), 'hex')
    INTO schema_fingerprint
    FROM definitions;

    IF schema_fingerprint IS DISTINCT FROM '10ae62d0b10d82437a86cf946a74642f7892b17c33a5a702f34a0b1326d5b903' THEN
        RAISE EXCEPTION 'Unrecognized untracked TripPlanner schema (fingerprint: %)', schema_fingerprint
            USING HINT = 'Compare the database with the W0 initdb schema before retrying.';
    END IF;
END
$$;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_available_extensions WHERE name = 'pg_stat_statements') THEN
        CREATE EXTENSION IF NOT EXISTS pg_stat_statements;
    END IF;
END
$$;

ALTER TABLE trip_day ADD UNIQUE (id, trip_id);

ALTER TABLE day_item
    ADD CONSTRAINT day_item_day_trip_fk
        FOREIGN KEY (day_id, trip_id) REFERENCES trip_day (id, trip_id) ON DELETE CASCADE,
    DROP CONSTRAINT day_item_trip_id_fkey,
    DROP CONSTRAINT day_item_day_id_fkey,
    DROP CONSTRAINT day_item_day_id_seq_key,
    ADD CONSTRAINT day_item_day_seq_uniq UNIQUE (day_id, seq) DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE place
    ADD COLUMN district text,
    ADD COLUMN priority smallint NOT NULL DEFAULT 2 CHECK (priority BETWEEN 1 AND 3),
    ADD COLUMN archived boolean NOT NULL DEFAULT false,
    ADD COLUMN updated_at timestamptz;

UPDATE place SET updated_at = created_at;

ALTER TABLE place
    ALTER COLUMN updated_at SET NOT NULL,
    ALTER COLUMN updated_at SET DEFAULT now();

DROP INDEX place_city_name_idx;
CREATE INDEX place_city_district_idx ON place (city, district);
