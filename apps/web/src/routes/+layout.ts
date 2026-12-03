// SPA 模式：由 Caddy 送靜態檔，所有資料在瀏覽器打 /api。
// prerender 必須關閉，否則 /trips/[id] 這種帶參數的路由無法在建置時產生。
export const prerender = false;
export const ssr = false;
