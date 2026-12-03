#!/usr/bin/env bash
# 依檔名順序套用 db/migrations/*.sql，並記錄在 schema_migrations。
#
# 用法（compose 的 migrate 服務會自動呼叫）：
#   DATABASE_URL=postgresql://user:pass@db:5432/tripplanner bash /scripts/migrate.sh
#
# 規則：
#   - 每個 migration 自帶 BEGIN/COMMIT；本腳本移除那兩行，改用
#     --single-transaction 包住「migration + 版本記錄」，避免套用了卻沒記錄。
#   - 已套用的檔案若內容變了（checksum 不同）就中止：已合併的 migration 不可改。
#   - 失敗即中止（ON_ERROR_STOP），該檔不會留下半套變更。
#   - 舊 volume（由 initdb 建表、還沒有 schema_migrations）會先 baseline，
#     避免第一次導入 runner 時重跑 001 失敗。
set -euo pipefail

MIGRATIONS_DIR="${MIGRATIONS_DIR:-/migrations}"
: "${DATABASE_URL:?DATABASE_URL is required}"

psql_run() {
    psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -q "$@"
}

psql_run -c "
    CREATE TABLE IF NOT EXISTS schema_migrations (
        version    text PRIMARY KEY,
        checksum   text NOT NULL,
        applied_at timestamptz NOT NULL DEFAULT now()
    );
"

shopt -s nullglob
files=("$MIGRATIONS_DIR"/*.sql)
if [ ${#files[@]} -eq 0 ]; then
    echo "migrate: no .sql files in $MIGRATIONS_DIR" >&2
    exit 1
fi

record() {
    local version="$1" file="$2"
    local checksum
    checksum="$(sha256sum "$file" | cut -d' ' -f1)"
    psql_run -c "INSERT INTO schema_migrations (version, checksum)
                 VALUES ('${version}', '${checksum}')
                 ON CONFLICT (version) DO NOTHING"
}

# --- baseline：只處理「runner 上線前就已存在的 volume」 ---------------------
recorded_count="$(psql_run -tAc "SELECT count(*) FROM schema_migrations")"
if [ "$recorded_count" = "0" ]; then
    has_trip="$(psql_run -tAc "SELECT to_regclass('public.trip') IS NOT NULL")"
    has_place_district="$(psql_run -tAc "
        SELECT count(*) FROM information_schema.columns
        WHERE table_name = 'place' AND column_name = 'district'")"
    if [ "$has_trip" = "t" ]; then
        echo "migrate: 偵測到既有 schema 但無版本記錄，先 baseline"
        for file in "${files[@]}"; do
            version="$(basename "$file")"
            case "$version" in
                001_*)
                    record "$version" "$file"
                    echo "migrate: baseline $version" ;;
                002_*)
                    if [ "$has_place_district" = "1" ]; then
                        record "$version" "$file"
                        echo "migrate: baseline $version"
                    fi ;;
            esac
        done
    fi
fi

# --- 套用未記錄的檔案 -------------------------------------------------------
applied_count=0
skipped_count=0
tmp="$(mktemp)"
trap 'rm -f "$tmp"' EXIT

for file in "${files[@]}"; do
    version="$(basename "$file")"
    checksum="$(sha256sum "$file" | cut -d' ' -f1)"
    recorded="$(psql_run -tAc "SELECT checksum FROM schema_migrations WHERE version = '${version}'")"

    if [ -n "$recorded" ]; then
        if [ "$recorded" != "$checksum" ]; then
            echo "migrate: $version 已套用但內容已變更（checksum 不符）。" >&2
            echo "migrate: 已合併的 migration 不可修改，請新增下一個檔案。" >&2
            exit 1
        fi
        echo "migrate: skip $version (already applied)"
        skipped_count=$((skipped_count + 1))
        continue
    fi

    # 移除檔案最外層的 BEGIN;/COMMIT;，讓 --single-transaction 統一包住。
    sed -E 's/^[[:space:]]*(BEGIN|COMMIT)[[:space:]]*;[[:space:]]*$//' "$file" > "$tmp"
    printf "\nINSERT INTO schema_migrations (version, checksum) VALUES ('%s', '%s');\n" \
        "$version" "$checksum" >> "$tmp"

    echo "migrate: apply $version"
    if ! psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -q --single-transaction -f "$tmp"; then
        echo "migrate: $version 失敗，已回滾，未記錄版本。" >&2
        exit 1
    fi
    applied_count=$((applied_count + 1))
done

echo "migrate: done (applied=${applied_count}, skipped=${skipped_count})"
