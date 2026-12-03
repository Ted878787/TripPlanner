#!/bin/sh
# 依檔名順序套用 db/migrations/*.sql，並記錄在 schema_migrations。
# 每個檔案與它的紀錄在同一個交易內完成；已套用的檔案若內容變動就中止，
# 因為 forward-only 政策要求新增 migration，而不是改舊檔。
set -eu

: "${DATABASE_URL:?DATABASE_URL is required}"
MIGRATIONS_DIR="${MIGRATIONS_DIR:-/migrations}"

psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -q <<'SQL'
SET client_min_messages = warning;
CREATE TABLE IF NOT EXISTS schema_migrations (
    filename   text PRIMARY KEY,
    checksum   text NOT NULL,
    applied_at timestamptz NOT NULL DEFAULT now()
);
SQL

found=0
for file in "$MIGRATIONS_DIR"/*.sql; do
    [ -e "$file" ] || continue
    found=1
    name=$(basename "$file")
    checksum=$(sha256sum "$file" | cut -d' ' -f1)

    psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -q <<SQL
BEGIN;
SELECT pg_advisory_xact_lock(hashtext('tripplanner:migrations')) \gset
SELECT count(*) AS present,
       coalesce(bool_or(checksum = '$checksum'), false) AS unchanged
  FROM schema_migrations
 WHERE filename = '$name' \gset
\if :present
  \if :unchanged
    \echo 'skip $name'
  \else
    \echo 'migration $name changed after it was applied; add a new migration instead'
    DO \$\$ BEGIN RAISE EXCEPTION 'stale migration $name'; END \$\$;
  \endif
\else
  \i $file
  INSERT INTO schema_migrations (filename, checksum) VALUES ('$name', '$checksum');
  \echo 'apply $name'
\endif
COMMIT;
SQL
done

if [ "$found" -eq 0 ]; then
    echo "no migrations found in $MIGRATIONS_DIR" >&2
    exit 1
fi

echo "migrations up to date"
