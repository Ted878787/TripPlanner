# TripPlanner

個人自用的旅遊行程規劃工具：輸入目的地、天數與節奏，自動排出可照著走的逐日行程，並且每一格都能彈性調整。

v1 只在 tailnet 內提供，不開 Funnel。

## 結構

```
apps/api/          FastAPI，單一 worker
apps/web/          SvelteKit，adapter-static
openapi/           API 契約，前端型別由它產生
db/migrations/     forward-only migration
db/scripts/        migrate、POI 匯入、備份與還原演練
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

打開 `http://127.0.0.1:8080` 可以看到前端骨架。

migration 由 compose 的 `migrate` 服務在 api 啟動前套用，記錄在 `schema_migrations`。

匯入景點種子（可重跑，同一 `source_id` 只會更新；寫入需要 api image 內有 psycopg）：

```bash
docker compose -f deploy/compose/docker-compose.yml exec -T api \
  python /db/scripts/import_poi.py /db/seed/poi-seed-v1.json --check
```

備份與還原演練：

```bash
BACKUP_EXTERNAL_DIR=/mnt/d/tripplanner-backups db/scripts/backup.sh
db/scripts/restore_verify.sh
```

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

部署由 home server 上的 agent 負責，本 repo 不配置 CI。Compose 檔案與環境範本已備妥；部署前請確認 `.env` 的密碼、Tailscale 設定與備份路徑。

## 決策

見 `docs/adr/`。目前涵蓋技術棧、資料模型、認證邊界、排程契約、資料庫變更與備份。
