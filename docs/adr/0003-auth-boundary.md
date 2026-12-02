# ADR-0003：認證邊界與 Funnel 開啟條件

- 狀態：已接受
- 日期：2026-12-02
- 決策者：首席軟體工程師、Product Manager

## 背景

服務要讓使用者在外面用手機打開，但只有使用者與太太兩人使用。公開上網會帶來一整套認證、限流與攻擊面；Tailscale 已經在現有環境中。

## 決策

- v1 不開 Tailscale Funnel，只允許 tailnet 內的裝置存取。
- v1 不做應用層認證。能連上服務的前提是已加入使用者的 tailnet。
- Tailscale 安裝在 Windows 宿主，不裝在 WSL 內，避免 WSL 重啟或休眠造成離線。
- Caddy 只綁 `127.0.0.1:8080`，資料庫與 API 不對外發布。

未來開啟 Funnel 的觸發條件（任一成立）：

1. 需要在未加入 tailnet 的裝置上使用。
2. 需要分享行程給不在 tailnet 的人。

開啟時的做法：

- 一組共用密碼 + Argon2id。
- Server-side session cookie（`HttpOnly; Secure; SameSite=Lax`）。
- 登入與寫入 API 限流。
- 不使用 Caddy basicauth：無法登出與撤銷、瀏覽器快取憑證、對 fetch 與手機體驗差。

## 後果

- v1 少做一整套認證子系統，省下 1–2 天。
- 安全邊界是 tailnet；裝置遺失時要到 Tailscale 撤銷該節點。
- 沒有應用層登入紀錄，兩人自用可接受。

## 替代方案

- 一開始就開 Funnel + 認證：安全但成本與範圍都放大，否決。
- Caddy basicauth：零程式碼，但登出、撤銷與手機體驗差，僅保留為未來選項。
