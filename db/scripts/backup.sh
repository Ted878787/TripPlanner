#!/usr/bin/env bash
# 每日 pg_dump -Fc；滿 7 天輪替；每週日另存一份保留 30 天；
# 可選擇同步到 WSL 之外的目錄（ADR-0005 要求至少一份異地）。
#
# 用法：
#   BACKUP_DIR=/var/backups/tripplanner BACKUP_EXTERNAL_DIR=/mnt/d/tripplanner-backups \
#       db/scripts/backup.sh
#
# 環境變數：
#   DB_ACCESS=compose|direct   預設 compose，透過 docker compose exec db 執行
#   DATABASE_URL                direct 模式必填
#   BACKUP_DIR                 預設 /var/backups/tripplanner
#   BACKUP_EXTERNAL_DIR        異地目錄；未設定會警告
#   STRICT_EXTERNAL=1          未設定異地目錄時直接失敗
#   KEEP_DAILY_DAYS=7 / KEEP_WEEKLY_DAYS=30
set -euo pipefail
umask 077

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
COMPOSE_FILE="${COMPOSE_FILE:-$REPO_ROOT/deploy/compose/docker-compose.yml}"
DB_ACCESS="${DB_ACCESS:-compose}"
BACKUP_DIR="${BACKUP_DIR:-/var/backups/tripplanner}"
KEEP_DAILY_DAYS="${KEEP_DAILY_DAYS:-7}"
KEEP_WEEKLY_DAYS="${KEEP_WEEKLY_DAYS:-30}"
STAMP="$(date +%Y%m%d-%H%M%S)"
DAILY_DIR="$BACKUP_DIR/daily"
WEEKLY_DIR="$BACKUP_DIR/weekly"

mkdir -p "$DAILY_DIR" "$WEEKLY_DIR"

compose() {
    docker compose -f "$COMPOSE_FILE" "$@"
}

if [ "$DB_ACCESS" = "compose" ]; then
    DB_NAME="$(compose exec -T db sh -c 'printf %s "$POSTGRES_DB"')"
    DUMP="$DAILY_DIR/${DB_NAME:-tripplanner}-${STAMP}.dump"
    echo "backup: dump from compose db → $DUMP"
    compose exec -T db sh -c 'exec pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$DUMP"
    echo "backup: verify archive readability"
    compose exec -T db pg_restore -l < "$DUMP" > /dev/null
else
    : "${DATABASE_URL:?DATABASE_URL is required when DB_ACCESS=direct}"
    DUMP="$DAILY_DIR/tripplanner-${STAMP}.dump"
    echo "backup: dump from DATABASE_URL → $DUMP"
    pg_dump "$DATABASE_URL" -Fc > "$DUMP"
    pg_restore -l "$DUMP" > /dev/null
fi

SIZE="$(du -h "$DUMP" | cut -f1)"
SHA="$(sha256sum "$DUMP" | cut -d' ' -f1)"
echo "$SHA  $(basename "$DUMP")" > "$DUMP.sha256"
echo "backup: ok ${SIZE} sha256=${SHA:0:16}…"

# 週日另存一份；保留 30 天。
if [ "$(date +%u)" -eq 7 ]; then
    cp -p "$DUMP" "$WEEKLY_DIR/"
    cp -p "$DUMP.sha256" "$WEEKLY_DIR/"
    echo "backup: weekly copy → $WEEKLY_DIR"
fi

find "$DAILY_DIR" -maxdepth 1 -type f -name '*.dump*' -mtime "+$KEEP_DAILY_DAYS" -print -delete
find "$WEEKLY_DIR" -maxdepth 1 -type f -name '*.dump*' -mtime "+$KEEP_WEEKLY_DAYS" -print -delete

if [ -n "${BACKUP_EXTERNAL_DIR:-}" ]; then
    mkdir -p "$BACKUP_EXTERNAL_DIR"
    cp -p "$DUMP" "$DUMP.sha256" "$BACKUP_EXTERNAL_DIR/"
    echo "backup: off-host copy → $BACKUP_EXTERNAL_DIR"
elif [ "${STRICT_EXTERNAL:-0}" = "1" ]; then
    echo "backup: BACKUP_EXTERNAL_DIR 未設定，違反 ADR-0005 的異地備份要求。" >&2
    exit 2
else
    echo "backup: WARN 沒有異地副本（設定 BACKUP_EXTERNAL_DIR 指向 WSL 之外的磁碟）" >&2
fi
