#!/usr/bin/env bash
# 還原演練：把一份 dump 還原到臨時資料庫，驗完就刪。
# 目的是證明備份真的可用，不是只看檔案存在。
#
# 用法：
#   db/scripts/restore_verify.sh                      # 用 daily 目錄最新一份
#   db/scripts/restore_verify.sh /path/to/x.dump
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
COMPOSE_FILE="${COMPOSE_FILE:-$REPO_ROOT/deploy/compose/docker-compose.yml}"
DB_ACCESS="${DB_ACCESS:-compose}"
BACKUP_DIR="${BACKUP_DIR:-/var/backups/tripplanner}"

DUMP="${1:-}"
if [ -z "$DUMP" ]; then
    DUMP="$(find "$BACKUP_DIR/daily" -maxdepth 1 -type f -name '*.dump' -printf '%T@ %p\n' \
        | sort -nr | head -1 | cut -d' ' -f2-)"
fi
if [ -z "$DUMP" ] || [ ! -f "$DUMP" ]; then
    echo "restore_verify: 找不到 dump（$DUMP）" >&2
    exit 1
fi

TARGET_DB="tripplanner_verify_$(date +%Y%m%d_%H%M%S)_$$"
START="$(date +%s)"
echo "restore_verify: $DUMP → $TARGET_DB"

compose() { docker compose -f "$COMPOSE_FILE" "$@"; }

create_db() {
    if [ "$DB_ACCESS" = "compose" ]; then
        compose exec -T -e TARGET_DB="$TARGET_DB" db \
            sh -c 'createdb -U "$POSTGRES_USER" -T template0 "$TARGET_DB"'
    else
        createdb "$TARGET_DB"
    fi
}

drop_db() {
    if [ "$DB_ACCESS" = "compose" ]; then
        compose exec -T -e TARGET_DB="$TARGET_DB" db \
            sh -c 'dropdb -U "$POSTGRES_USER" --if-exists "$TARGET_DB"'
    else
        dropdb --if-exists "$TARGET_DB"
    fi
}

restore_db() {
    if [ "$DB_ACCESS" = "compose" ]; then
        compose exec -T -e TARGET_DB="$TARGET_DB" db \
            sh -c 'pg_restore -U "$POSTGRES_USER" -d "$TARGET_DB" --no-owner --no-privileges' < "$DUMP"
    else
        pg_restore -d "$TARGET_DB" --no-owner --no-privileges < "$DUMP"
    fi
}

query() {
    if [ "$DB_ACCESS" = "compose" ]; then
        compose exec -T -e TARGET_DB="$TARGET_DB" db \
            sh -c 'psql -U "$POSTGRES_USER" -d "$TARGET_DB" -v ON_ERROR_STOP=1 -tAc "$0"' "$1"
    else
        psql -d "$TARGET_DB" -v ON_ERROR_STOP=1 -tAc "$1"
    fi
}

cleanup() {
    drop_db >/dev/null 2>&1 || true
}
trap cleanup EXIT

create_db
# pg_restore 對「已存在的物件」會回非零；空的臨時庫不該出現，所以直接視為失敗。
restore_db

ROWS="$(query "SELECT 'trip='||(SELECT count(*) FROM trip)
  ||' trip_day='||(SELECT count(*) FROM trip_day)
  ||' place='||(SELECT count(*) FROM place)
  ||' day_item='||(SELECT count(*) FROM day_item)")"
DUP_SEQ="$(query "SELECT count(*) FROM (
    SELECT day_id, seq FROM day_item GROUP BY day_id, seq HAVING count(*) > 1
) d")"
MISMATCH="$(query "SELECT count(*) FROM day_item di
    JOIN trip_day td ON td.id = di.day_id WHERE td.trip_id <> di.trip_id")"
MISSING_COORD="$(query "SELECT count(*) FROM place WHERE lat IS NULL")"

ELAPSED=$(( $(date +%s) - START ))
echo "restore_verify: $ROWS"
echo "restore_verify: 座標缺漏 ${MISSING_COORD} 筆（僅提醒，不影響還原）"

if [ "$DUP_SEQ" != "0" ] || [ "$MISMATCH" != "0" ]; then
    echo "restore_verify: FAIL dup_seq=$DUP_SEQ trip_mismatch=$MISMATCH" >&2
    exit 1
fi

echo "restore_verify: PASS（${ELAPSED}s，臨時庫已刪除）"
