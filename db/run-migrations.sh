#!/bin/sh
# 依檔名順序套用 db/migrations/*.sql。每個檔案與紀錄在同一交易完成。
set -eu

: "${DATABASE_URL:?DATABASE_URL is required}"
MIGRATIONS_DIR="${MIGRATIONS_DIR:-/migrations}"

found=0
for file in "$MIGRATIONS_DIR"/*.sql; do
    [ -e "$file" ] || continue
    found=1
    name=$(basename "$file")
    checksum=$(sha256sum "$file")
    checksum=${checksum%% *}

    psql -X "$DATABASE_URL" -v ON_ERROR_STOP=1 -q \
        -v migration_name="$name" -v checksum="$checksum" \
        -v migration_file="$file" -v w0_file="$MIGRATIONS_DIR/legacy/w0.sql" <<'SQL'
BEGIN;
SET LOCAL search_path = public, pg_temp;
SET LOCAL quote_all_identifiers = off;
SET LOCAL client_min_messages = warning;
SELECT pg_advisory_xact_lock(hashtext('tripplanner:migrations')) \gset

CREATE TABLE IF NOT EXISTS schema_migrations (
    filename   text PRIMARY KEY,
    checksum   text NOT NULL,
    applied_at timestamptz NOT NULL DEFAULT now()
);

SELECT count(*) > 0 AS present,
       coalesce(bool_or(checksum = :'checksum'), false) AS unchanged
  FROM schema_migrations
 WHERE filename = :'migration_name' \gset

\if :present
  \if :unchanged
    \echo 'skip' :migration_name
  \else
    \echo 'migration changed after it was applied:' :migration_name
    DO $$ BEGIN RAISE EXCEPTION 'stale migration; add a new migration instead'; END $$;
  \endif
\else
  SELECT :'migration_name' = '001_init.sql' AND EXISTS (
      SELECT 1 FROM pg_class
      WHERE relnamespace = 'public'::regnamespace
        AND relname IN ('trip', 'trip_day', 'place', 'day_item')
  ) AS upgrade_w0 \gset
  \if :upgrade_w0
    \i :w0_file
  \else
    \i :migration_file
  \endif
  INSERT INTO schema_migrations (filename, checksum) VALUES (:'migration_name', :'checksum');
\endif
COMMIT;
\if :present
\else
  \echo 'apply' :migration_name
\endif
SQL
done

if [ "$found" -eq 0 ]; then
    echo "no migrations found in $MIGRATIONS_DIR" >&2
    exit 1
fi

echo "migrations up to date"
