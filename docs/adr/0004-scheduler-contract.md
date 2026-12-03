# ADR-0004：排程契約與策略

- 狀態：已接受
- 日期：2026-12-02
- 決策者：資深後端工程師、首席軟體工程師

## 背景

第一版用貪婪排程，但未來可能換成 OR-Tools。若不先把輸入、輸出與衝突語意定死，換引擎會連帶改 API 與前端。

## 決策

排程核心是純函式，決定性輸出：

輸入：

- `trip`：日期區間、每日起訖、節奏。
- `days`：每日時間窗。
- `places`：候選景點（座標、建議停留、營業時間、`district`、`priority` 1–3）。
- `locks`：不可移動的景點，唯一來源是 `day_item.locked`，不從 request 傳入。
- `mode`：`strict` 或 `relaxed`。

輸出：

- 每日排序後的 `day_item` 清單（含 `seq` 與預估起訖）。
- `unplanned`：未排入的景點。
- `conflicts`：結構化診斷（`day`、`kind`、`message`、`suggestion`）。

語意：

- `strict`：排不下就回衝突診斷，不硬排、不自動放寬。
- `relaxed`：允許放掉低優先景點，但要在 `unplanned` 明確列出。
- 不做隱性 fallback；排出來但很爛必須能歸因。

一致性與寫入模型：

- `day_item.seq` 持久化並加 `UNIQUE (day_id, seq)`；約束可延遲，交易內整批重編。
- 採逐項 PATCH，前端不送整份行程，也不自行編 `seq`；伺服器在同一交易內重編受影響日期的順序。
- 同日拖曳用 `PATCH /trips/{id}/days/{date}/order` 一次送完整 id 順序；換天用 `PATCH /day-items/{id}` 帶 `dayDate` 與 `position`。
- `version` 掛在 `trip`，修改已存在的行程時帶目前 `version`，過期回 409 並附 `currentVersion`。刪除整趟行程時，`DELETE /trips/{id}?version=…` 一併刪除每日行程及其項目。
- 修改行程日期區間時保留重疊日期及其項目，同一交易補齊新增日期。縮短區間若會移除已有項目的日期，回 422 並保留原資料。
- 匯出端點 W1 就提供：`GET /trips/{id}/export?format=ics|text`。

## 後果

- 貪婪只是其中一個實作；未來換 OR-Tools 時 API 與前端不變。
- 固定測資可做 golden test，輸出可重現。
- 不承諾「換引擎零改動」；演算法行為與測試仍需調整。

## 替代方案

- 直接上 OR-Tools：第一版不需要，且增加記憶體與建模時間。
- 隱性放寬（排不下就自動丟點）：使用者無法得知行程為何變少，否決。
