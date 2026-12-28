# Agent Loop 閉環規則（RULES）

> 去識別通用版：不含個人姓名、帳號、路徑、主機、密鑰或私有專案資訊。
> 佔位符如 `<owner>`、`<date>`、`<path>` 必須在執行前以工單實際值取代；未取代不得開工。

## 1. 唯一事實來源

- 本檔為閉環規則；`policy.yaml` 為機器可讀門檻；兩者衝突時停工並回報，不得自行擇一。
- `SKILL.md` 說明工單流程；本檔約束所有執行者（含子代理與排程工作）。
- 規則變更必須同步更新 `RULES.md` 與 `policy.yaml`，並通過 `preflight.py`。

## 2. 開工門檻（Preflight）

開工前依序執行，任一失敗即停：

1. `python3 session_start.py`：載入規則、檢查佇列鎖與檢查點。
2. `python3 preflight.py`：檢查檔案完整、政策一致、去識別掃描。
3. `python3 guard.py <work-order.json>`：驗證工單欄位與預算。
4. 取得佇列鎖：`python3 queue_lock.py acquire --owner <owner> --work-order <id>`。

## 3. 工單必填欄位

`id`、`title`、`owner`、`verifier`、`deadline`、`scope_in`、`scope_out`、
`acceptance_criteria`、`budget`（`max_attempts`、`max_minutes`、`max_cost`）、
`evidence_required`、`stop_conditions`、`handoff_to`。

- `owner != verifier`：執行者不得驗收自己的產出。
- `deadline` 必須為含時區的 ISO 8601 時間，且不得早於開工時間。
- 範圍外事項一律不做；需要擴大範圍時先更新工單並重新通過 guard。

## 4. 執行迴圈

```text
PLAN -> ACT -> OBSERVE -> VERIFY -> (PASS: CLOSE | FAIL: REPLAN | STOP)
```

- 每輪只做一個可驗證的最小步驟；步驟前寫預期，步驟後寫實際與證據連結。
- 證據必須可重現：指令、輸出摘要、檔案路徑（相對路徑）、截圖或連結。
- 沒有證據不得宣稱完成；「已處理」不是證據。
- 同一錯誤連續失敗 2 次必須換方法；達 `max_attempts` 必須停止並升級。

## 5. 第七鉤子（Closure Hook）

宣稱完成前必須逐項回答，缺一不可關閉：

1. 驗收標準是否逐條通過？證據在哪？
2. 是否由非執行者驗證（`verifier`）？
3. 是否留下可重現的證據與回滾方式？
4. 是否更新檢查點與交接摘要？
5. 是否釋放佇列鎖？
6. 是否掃描產出中的個資與密鑰（去識別）？
7. 若未完成：卡點、已嘗試方法、下一步與負責人是什麼？

## 6. 停止與升級

立即停止並回報（不得硬撐）：預算耗盡、期限已過、權限不足、需要密鑰或個資、
證據互相矛盾、外部系統狀態不明、可能造成不可逆影響。
回報格式：`狀態 / 已完成 / 證據 / 卡點 / 已嘗試 / 下一步 / 負責人 / 期限`。

## 7. 去識別與安全

- 禁止寫入：真實姓名、帳號、電子郵件、電話、身分證件號、住址、
  絕對家目錄路徑、私有主機名/IP、權杖、密碼、私鑰、連線字串。
- 範例一律使用佔位符或虛構值（如 `WO-YYYYMMDD-001`、`<owner>`）。
- 密鑰只從環境變數或密鑰管理服務讀取，永不寫入檔案或日誌。
- 發布前執行 `python3 preflight.py --scan <path>`；命中即修復後重掃。

## 8. 佇列與併發

- 同一佇列同時只允許一個持有者；鎖含 `owner`、`work_order`、`acquired_at`、`expires_at`。
- 鎖過期才可接管，且必須在交接摘要記錄接管原因。
- 完成、停止或升級時都必須釋放鎖；異常結束由過期機制回收。

## 9. 檔案對照

| 檔案 | 用途 |
| --- | --- |
| `RULES.md` | 本規則（人類可讀） |
| `policy.yaml` | 門檻與開關（機器可讀） |
| `guard.py` | 工單欄位、預算、驗收分離驗證 |
| `session_start.py` | 開工載入規則、鎖與檢查點檢查 |
| `inject_rules.py` | 將規則冪等注入提示/上下文檔 |
| `queue_lock.py` | 佇列鎖 acquire/release/status |
| `preflight.py` | 完整性、一致性與去識別掃描 |
