# TripPlanner

個人自用的旅遊行程規劃工具：輸入目的地、天數與節奏，自動排出可照著走的逐日行程，並且每一格都能彈性調整。

v1 只在 tailnet 內提供，不開 Funnel。

## 結構

```
apps/api/          FastAPI，單一 worker
apps/web/          SvelteKit，adapter-static
openapi/           API 契約，前端型別由它產生
db/migrations/     forward-only migration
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

## CI

每個 PR 跑：API lint／test、前端 check／build、OpenAPI 型別是否過期、Compose 起棧並確認 `/api/healthz` 與 migration 建表。

## 決策

見 `docs/adr/`。目前涵蓋技術棧、資料模型、認證邊界、排程契約、資料庫變更與備份。
