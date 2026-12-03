# TripPlanner

個人自用的旅遊行程規劃工具：輸入目的地、天數與節奏，自動排出可照著走的逐日行程，並且每一格都能彈性調整。

v1 只在 tailnet 內提供，不開 Funnel。

## 結構

```
apps/api/          FastAPI，單一 worker
apps/web/          SvelteKit，adapter-static
openapi/           API 契約，前端型別由它產生
db/migrations/     forward-only migration（由 db/run-migrations.sh 套用）
deploy/compose/    Docker Compose、Caddy、環境範本
docs/adr/          架構決策紀錄
```

## 本機啟動

```bash
cp deploy/compose/.env.example deploy/compose/.env
# 修改 .env 內的 POSTGRES_PASSWORD
docker compose -f deploy/compose/docker-compose.yml up -d --build
curl http://127.0.0.1:8080/api/healthz   # {"status":"ok"}
```

打開 `http://127.0.0.1:8080/trips` 查看行程列表。新資料庫會顯示空列表。

Compose 啟動時會先跑一次性的 `migrate` 服務，依 `db/migrations` 檔名順序套用，並把結果記在 `schema_migrations`；成功後 API 才啟動。要對其他資料庫手動套用：

```bash
DATABASE_URL=postgresql://user:pass@host:5432/db MIGRATIONS_DIR=db/migrations sh db/run-migrations.sh
```

已套用的 migration 內容不可再改。需要變更時新增下一個編號的檔案。

### W0 或現行 001 升級至 W1

1. 從既有部署的 `deploy/compose` 目錄暫停 API、Caddy 和其他寫入端。沿用原本的 Compose 專案名稱、`.env` 和資料庫 volume，確認備份可在獨立的臨時資料庫還原，再繼續升級。

   ```bash
   docker compose stop caddy api
   mkdir -p backups
   backup_file=$(mktemp backups/tripplanner-pre-w1.XXXXXX)
   docker compose exec -T db sh -c 'pg_dump -Fc -U "$POSTGRES_USER" -d "$POSTGRES_DB"' > "$backup_file"
   ```

2. 切換至審查通過的 W1 commit。在該版本的 `deploy/compose` 目錄，使用相同的 Compose 專案啟動資料庫並執行 migration。

   ```bash
   docker compose up -d --wait db
   docker compose run --rm migrate
   ```

3. 查核 `public.schema_migrations` 有 `001_init.sql` 與 `002_place_quality.sql`，並核對升級前後的行程和景點筆數。重跑 `docker compose run --rm migrate` 應顯示兩個檔案皆為 `skip`。
4. 從同一個 commit 重建並啟動 API 和 Caddy。Caddy 映像內含前端靜態檔案。

   ```bash
   git rev-parse HEAD
   docker compose up -d --build --wait api caddy
   curl -fsS http://127.0.0.1:8080/api/healthz
   curl -fsS http://127.0.0.1:8080/api/trips
   ```

   `/api/trips` 須回傳 HTTP 200 與 JSON 陣列。若資料庫已有行程，開啟 `/trips` 並點進一筆，再重新整理詳細頁，確認日期與已有景點都能載入。

首次啟動從 `001_init.sql` 建表。已記錄現行 001 的資料庫只套用 002。由 W0 initdb 直接建立且符合 `3526b98` 表結構的資料庫，會先原地升級到現行 001 並在同一交易補登其 checksum，再套用 002。W0 景點的 `updated_at` 以原 `created_at` 補值，`priority` 和 `archived` 使用現行預設值。

002 會保留待轉換的原始營業時間 JSON 於 `place.legacy_opening_hours`，將能確認的每日時段或全天營業補成新格式。無法確認的營業時間在 API 中會顯示為未設定，遷移會輸出景點 ID，供部署後核對。可用以下查詢找出尚待確認的景點與原始資料。

```sql
SELECT id, name, legacy_opening_hours
FROM place
WHERE legacy_opening_hours IS NOT NULL AND opening_hours IS NULL
ORDER BY id;
```

遇到未辨識的表結構、實驗分支的不同遷移紀錄格式、checksum 不符或資料違反新約束時，保留原 volume 並讓失敗的遷移回滾。若 W0 的 `day_item.trip_id` 和所屬日期的 `trip_id` 不一致，先確認正確行程再修資料。若 002 因座標約束失敗，檢查座標是否成對提供且在有效範圍。修正並重跑原命令，已成功的 001 會跳過。

## 開發

API：

```bash
cd apps/api
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check .
pytest
uvicorn app.main:app --reload
```

前端：

```bash
cd apps/web
npm ci
npm run gen:api   # 由 openapi/openapi.yaml 產生 TypeScript 型別
npm run check
npm run build
```

## 部署

部署由 home server 上的 agent 負責，本 repo 不配置 CI。部署前確認 `.env` 的密碼、Tailscale 設定與備份路徑。W1 這次交付包含行程與景點的查詢、增刪改，以及行程匯出。排程、行程項目編輯與日期內重排的端點仍待實作。

## 決策

見 `docs/adr/`。目前涵蓋技術棧、資料模型、認證邊界、排程契約、資料庫變更與備份。
