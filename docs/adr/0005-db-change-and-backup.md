# ADR-0005：資料庫變更與備份政策

- 狀態：已接受
- 日期：2026-12-02
- 決策者：資深 DBA

## 背景

服務跑在單機 WSL2 的 Docker 裡， hosted 在 Windows。WSL 的虛擬磁碟損壞時沒有其他副本；沒有實際還原過的備份不算備份。

## 決策

變更：

- migration forward-only，已合併的檔案不修改。
- 破壞性變更採 expand/contract，回滾＝部署前一版程式。
- schema 變更由 DBA 審，PR 需附變更影響與資料處理方式。

備份：

- 每日 `pg_dump -Fc`，保留 7 天；每週完整備份，保留 30 天。
- 至少一份放在 WSL 虛擬磁碟之外（Windows 磁碟或另一台機器）。
- 每月實際還原到臨時資料庫一次，並記錄結果。

資源：

- `db` 容器上限 2 GB，`shared_buffers` 512 MB，`work_mem` 8 MB，`max_connections` 30。
- 容器內的 page cache 計入 cgroup，不能假設會留給宿主。
- `pg_stat_statements` 開啟，`log_min_duration_statement = 200ms`。

## 補充：W1 實作

- 變更套用：`db/scripts/migrate.sh`（compose 的 `migrate` 服務），檔案順序＝版本，記錄於 `schema_migrations`。
- 備份：`db/scripts/backup.sh`。`pg_dump -Fc`、每日保留 7 份、週日另存一份保留 30 天、寫入 sha256、以 `pg_restore -l` 驗證可讀。
- 還原演練：`db/scripts/restore_verify.sh`，每月一次，負責人 DBA。還原到臨時庫後檢查四表列數、`seq` 重複、`trip_id` 與 `day_id` 錯配，驗完刪庫。
- RPO 24 小時；RTO 取決於一次還原時間（目前資料量為分鐘級）。沒有 WAL 歸檔，因此不提供 PITR。
- 異地副本由 `BACKUP_EXTERNAL_DIR` 指向 WSL 之外的磁碟；未設定會警告，`STRICT_EXTERNAL=1` 可讓備份直接失敗。
- `.env` 的資料庫密碼與 session key 不進 git，與資料備份分開保存，由部署 agent 負責。

## 後果

- 資料轉換需要兩個版本完成，但避免不可逆的 down migration。
- 備份成本低，還原演練是必要工時。
- 單機沒有 HA；機器或網路中斷就是服務中斷，這是已知取捨。

## 替代方案

- 託管 PostgreSQL：免費額度與隱私都不符合需求。
- 只做邏輯備份、不驗還原：無法保證可恢復，否決。
