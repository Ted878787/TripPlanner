# ADR-0001：技術棧與執行形態

- 狀態：已接受
- 日期：2026-12-02
- 決策者：首席軟體工程師、Product Manager

## 背景

產品是兩人自用的旅遊行程規劃工具，資料量小、併發低，但要在旅途中用手機開。團隊只有五人，時間以人週計，維運成本必須低。

## 決策

- 前端：SvelteKit，使用 `adapter-static`，建置成靜態檔，不使用 SSR。
- 後端：Python 3.12 + FastAPI，單一 worker。
- 反向代理：Caddy，同時送前端靜態檔與轉發 `/api/*`。
- 資料庫：PostgreSQL 16。
- 部署：單機 Docker Compose（db、api、caddy），只綁 `127.0.0.1:8080`。
- 對外：v1 只走 tailnet，不開 Funnel（見 ADR-0003）。

## 後果

- 只有三個容器，記憶體需求約 2.6–2.9 GB，適合 16 GB 的 home server。
- 沒有 SSR，前端全部走 API；沒有 SEO 需求，這是可接受的取捨。
- 單 worker 足以服務兩人；避免 in-process 快取與鎖在 worker 間不一致。
- 前端與 API 同源，不需要 CORS。

## 替代方案

- Jinja/HTMX 單體：更省資源，但調整行程的互動較難做。
- SvelteKit + Node SSR：多一個 Node 容器與 CI 複雜度，這個 MVP 不需要。
- Next.js：生態大，但對這個規模過重。
