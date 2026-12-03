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

打開 `http://127.0.0.1:8080` 可以看到前端骨架。

Compose 啟動時會先跑一次性的 `migrate` 服務，依 `db/migrations` 檔名順序套用，並把結果記在 `schema_migrations`；成功後 API 才啟動。要對其他資料庫手動套用：

```bash
DATABASE_URL=postgresql://user:pass@host:5432/db sh db/run-migrations.sh
```

已套用的 migration 內容不可再改；需要變更時新增下一個編號的檔案。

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
