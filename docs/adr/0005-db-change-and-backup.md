# ADR-0005：資料庫變更與備份政策

- 狀態：已接受
- 日期：2026-12-02
- 決策者：資深 DBA

## 背景

服務跑在單機 WSL2 的 Docker 裡， hosted 在 Windows。WSL 的虛擬磁碟損壞時沒有其他副本；沒有實際還原過的備份不算備份。

## 決策

變更：

- migration forward-only，已合併的檔案不修改。
- `db/run-migrations.sh` 在部署時以一次性 `migrate` 服務執行，成功後 API 才啟動；不再依賴 `docker-entrypoint-initdb.d`。
- 每個 migration 與 `schema_migrations` 紀錄同交易；已套用檔案內容變動即中止。
- 破壞性變更採 expand/contract，回滾＝部署前一版程式。
- schema 變更由 DBA 審，PR 需附變更影響與資料處理方式。

備份：

- 每日 `pg_dump -Fc`，保留 7 天；每週完整備份，保留 30 天。
- 至少一份放在 WSL 虛擬磁碟之外（Windows 磁碟或另一台機器）。
- 每月實際還原到臨時資料庫一次，並記錄結果。

資源：

- `db` 容器上限 2 GB，`shared_buffers` 512 MB，`work_mem` 8 MB，`max_connections` 30；由 compose 的 `command` 明確傳給 PostgreSQL。
- 容器內的 page cache 計入 cgroup，不能假設會留給宿主。
- `pg_stat_statements` 以 `shared_preload_libraries` 載入，`log_min_duration_statement = 200ms`。

## 後果

- 資料轉換需要兩個版本完成，但避免不可逆的 down migration。
- 備份成本低，還原演練是必要工時。
- 單機沒有 HA；機器或網路中斷就是服務中斷，這是已知取捨。

## 替代方案

- 託管 PostgreSQL：免費額度與隱私都不符合需求。
- 只做邏輯備份、不驗還原：無法保證可恢復，否決。
