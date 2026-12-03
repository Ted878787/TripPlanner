-- W1 景點資料品質。001 已建立排程欄位和 day_item 的約束。
-- 先保留舊 JSON，再把能判斷的格式補齊。無法判斷的時段留待人工確認。
ALTER TABLE place ADD COLUMN legacy_opening_hours jsonb;

WITH legacy AS (
    SELECT id, opening_hours
    FROM place
    WHERE opening_hours IS NOT NULL AND (
        jsonb_typeof(opening_hours) = 'object'
        AND jsonb_typeof(opening_hours -> 'allDay') = 'boolean'
        AND jsonb_typeof(opening_hours -> 'closedWeekdays') = 'array'
        AND jsonb_typeof(opening_hours -> 'closedDates') = 'array'
    ) IS NOT TRUE
), classified AS (
    SELECT id, opening_hours,
        CASE
            WHEN jsonb_typeof(opening_hours) <> 'object' THEN NULL
            WHEN (opening_hours - ARRAY[
                'allDay', 'open', 'close', 'closedWeekdays', 'closedDates', 'tz', 'note'
            ]) <> '{}'::jsonb THEN NULL
            WHEN (
                opening_hours ? 'closedWeekdays'
                AND jsonb_typeof(opening_hours -> 'closedWeekdays') IS DISTINCT FROM 'array'
            ) OR (
                opening_hours ? 'closedDates'
                AND jsonb_typeof(opening_hours -> 'closedDates') IS DISTINCT FROM 'array'
            ) THEN NULL
            WHEN opening_hours -> 'allDay' = 'true'::jsonb
                AND coalesce(opening_hours -> 'open', 'null'::jsonb) = 'null'::jsonb
                AND coalesce(opening_hours -> 'close', 'null'::jsonb) = 'null'::jsonb
                THEN true
            WHEN (NOT (opening_hours ? 'allDay') OR opening_hours -> 'allDay' = 'false'::jsonb)
                AND opening_hours ->> 'open' ~ '^([01][0-9]|2[0-3]):[0-5][0-9]$'
                AND opening_hours ->> 'close' ~ '^(([01][0-9]|2[0-3]):[0-5][0-9]|24:00)$'
                AND (opening_hours ->> 'open') COLLATE "C" < (opening_hours ->> 'close') COLLATE "C"
                THEN false
        END AS all_day
    FROM legacy
)
UPDATE place
SET legacy_opening_hours = classified.opening_hours,
    opening_hours = CASE WHEN classified.all_day IS NOT NULL THEN
        jsonb_build_object(
            'allDay', classified.all_day,
            'open', NULL::text,
            'close', NULL::text,
            'closedWeekdays', '[]'::jsonb,
            'closedDates', '[]'::jsonb
        ) || classified.opening_hours
    END
FROM classified
WHERE place.id = classified.id;

DO $$
DECLARE
    place_id uuid;
BEGIN
    FOR place_id IN
        SELECT id FROM place WHERE legacy_opening_hours IS NOT NULL AND opening_hours IS NULL
        ORDER BY id
    LOOP
        RAISE WARNING '營業時間待確認，原始 JSON 保存在 place.legacy_opening_hours，景點 ID：%', place_id;
    END LOOP;
END
$$;

ALTER TABLE place
    ADD CONSTRAINT place_latlon_pair CHECK ((lat IS NULL) = (lon IS NULL)),
    ADD CONSTRAINT place_lat_range CHECK (lat IS NULL OR lat BETWEEN -90 AND 90),
    ADD CONSTRAINT place_lon_range CHECK (lon IS NULL OR lon BETWEEN -180 AND 180),
    ADD CONSTRAINT place_opening_hours_shape CHECK (
        opening_hours IS NULL OR (
            jsonb_typeof(opening_hours) = 'object'
            AND opening_hours ?& ARRAY['allDay', 'closedWeekdays', 'closedDates']
            AND jsonb_typeof(opening_hours -> 'allDay') = 'boolean'
            AND jsonb_typeof(opening_hours -> 'closedWeekdays') = 'array'
            AND jsonb_typeof(opening_hours -> 'closedDates') = 'array'
        )
    );

CREATE INDEX place_priority_idx ON place (priority);
