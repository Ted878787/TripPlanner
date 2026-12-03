-- W1 景點資料品質。001 已建立排程欄位和 day_item 的約束。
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
