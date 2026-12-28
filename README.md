# agent-loop-skill — 資訊圖表說明

> 閉環工單 Agent Loop Skill：負責人、期限、證據、驗證與停止規則。
> 一句話：**先證明讀過規則（READ_OK），再通過 preflight，才准排入 queue 執行；執行全程由 guard 依 policy 把關。**

## 1. 全景圖（Infographic）

```mermaid
flowchart TD
    A["任務進來 owner / deadline / acceptance"] --> B["session inject inject_rules.py 冪等注入 RULES"]
    B --> C{"READ_OK ? agent 已讀 RULES.md 並回覆 READ_OK"}
    C -- "否" --> C1["不得執行：先讀 RULES.md 再回 READ_OK"]
    C1 --> C
    C -- "是" --> D["preflight 執行前檢查：檔案 / 權限 / 停止條件"]
    D --> E{"preflight 通過 ?"}
    E -- "否" --> E1["BLOCKED / needs_input：寫明缺什麼、等誰"]
    E -- "是" --> F["queue queue_lock.py 取鎖、去重、排序"]
    F --> G["guard guard.py 依 policy.yaml 檢查"]
    G --> H{"guard 放行 ?"}
    H -- "否" --> H1["拒絕或改道：不得繞過 guard"]
    H -- "是" --> I["執行一個最小步驟，留下證據 evidence"]
    I --> J{"驗證通過 ? 對照 acceptance"}
    J -- "否，未達上限" --> I
    J -- "否，達停止規則" --> K["STOP：回報 blocker 與下一步"]
    J -- "是" --> L["DONE：證據 + 連結回報"]
```

## 2. 七個關鍵詞，一張表看懂

| 關鍵詞 | 是什麼 | 檔案 | 輸入 → 輸出 | 沒做到會怎樣 |
|---|---|---|---|---|
| **READ_OK** | agent 已讀完規則的確認訊號 | `RULES.md` | 讀 `RULES.md` → 回覆 `READ_OK` | 未回 `READ_OK` 前不得執行任務 |
| **RULES** | 唯一規則來源（single source of truth） | `RULES.md` | 規則本文 → 所有 session 共用 | 各 session 自行發明規則、互相矛盾 |
| **guard** | 執行期守門員：必填、禁止事項、停止條件 | `guard.py` | 任務 / 動作 → 放行或拒絕 | 繞過 guard = 未授權執行 |
| **session inject** | 新 session 啟動時把 RULES 注入上下文 | `session_start.py` / `inject_rules.py` | `RULES.md` + 目標檔 → 冪等注入、sha256 標記 | session 不知道規則、重複注入 |
| **queue** | 工單排隊與互斥鎖，避免重複執行 | `queue_lock.py` | 任務 → 取鎖 / 等待 / 釋放 | 同一工單被跑兩次、互相覆寫 |
| **policy** | 機器可讀的政策設定 | `policy.yaml` | 必填檔案、禁止動作、停止上限 → guard / preflight 讀取 | 規則只在文字裡，程式無法檢查 |
| **preflight** | 執行前檢查（起飛前清單） | `preflight.py`（見下方現況） | 任務 + 環境 → PASS / BLOCKED | 缺檔案、缺權限還硬跑，中途才爆 |

## 3. 時序圖：一次任務怎麼跑

```mermaid
sequenceDiagram
    participant U as 使用者
    participant S as session inject
    participant A as Agent
    participant P as preflight
    participant Q as queue_lock
    participant G as guard + policy
    U->>S: 開新 session / 派工單
    S->>A: 注入 RULES.md（冪等，sha256 標記）
    A-->>U: READ_OK
    U->>P: 執行前檢查
    P-->>A: PASS 或 BLOCKED（缺什麼寫清楚）
    A->>Q: 取鎖、確認未重複
    Q-->>A: 鎖定成功
    A->>G: 每個動作送 guard 檢查
    G-->>A: 放行 / 拒絕
    A-->>U: DONE + 證據，或 STOP + blocker
    A->>Q: 釋放鎖
```

## 4. 各元件說明

### READ_OK
- 定義：agent 讀完 `RULES.md` 後回覆的確認訊號，是「可以開始」的閘門，不是禮貌用語。
- 規則：未回 `READ_OK` 前不執行；規則更新後，舊的 `READ_OK` 不算數，要重讀再回。

### RULES（`RULES.md`）
- 唯一規則來源：負責人、期限、證據、驗證、停止規則都以它為準。
- 其他檔案（`SKILL.md`、`policy.yaml`）與它衝突時，以 `RULES.md` 為準並回報衝突。

### guard（`guard.py`）
- 執行期檢查：必填欄位、禁止動作、停止條件（例如重試上限）是否被違反。
- guard 說不行就是不行：只能改道或回報，不得繞過、不得先做再說。

### session inject（`session_start.py` / `inject_rules.py`）
- 新 session 啟動時，把 `RULES.md` 冪等注入目標上下文；重跑不會重複貼上。
- 以 sha256 標記版本，規則改了能偵測到「注入的是舊版」。

### queue（`queue_lock.py`）
- 工單排隊與互斥：同一工單同時只准一個執行者。
- 取不到鎖就等待或回報，不搶跑、不重複執行。

### policy（`policy.yaml`）
- 機器可讀政策：必填檔案、禁止事項、停止上限等，讓 guard / preflight 能自動檢查。
- 改政策改這裡，不要只改聊天訊息。

### preflight
- 起飛前清單：必填檔案在不在、權限夠不夠、停止條件寫了沒、驗收標準是什麼。
- 結果只有兩種：`PASS` 才進 queue；`BLOCKED` 就寫明缺什麼、等誰，不硬跑。

## 5. 現況（2026-12-29 查核）

| 檔案 | 狀態 |
|---|---|
| `RULES.md` | ✅ 在 repo |
| `SKILL.md` | ✅ 在 repo |
| `guard.py` | ✅ 在 repo |
| `inject_rules.py` | ✅ 在 repo |
| `queue_lock.py` | ✅ 在 repo |
| `policy.yaml` | ✅ 在 repo |
| `session_start.py` | ✅ 在 repo |
| `preflight.py` | ⚠️ `RULES.md` / `policy.yaml` 有引用，repo 尚無此檔 |

> 上圖的 preflight 流程依 `RULES.md` 與 `policy.yaml` 的引用繪製；補上 `preflight.py` 後，本表改為 ✅。

## 6. 停止規則（STOP）

```mermaid
flowchart LR
    A["驗證失敗"] --> B{"達重試上限或缺外部輸入 ?"}
    B -- "否" --> C["修正後再跑一步"]
    B -- "是" --> D["STOP：回報 blocker、已做什麼、下一步等誰"]
```

- 不無限重試、不假裝完成：`DONE` 必須附證據，`STOP` 必須附 blocker。

## 7. 關鍵字：agent loop、Claude Code 與工單閉環

**agent-loop-skill** 是一個給 **Claude Code** 與其他 AI agent 使用的 **agent loop（代理迴圈）工單閉環** skill：把每件工作寫成工單（ticket），依「建單 → preflight 起飛前檢查 → queue 排隊取鎖 → 執行一步 → 驗證附證據 → DONE / STOP」循環推進，直到完成或明確停下。這就是 **工單閉環（closed-loop task tickets）**：沒有負責人、期限、證據與停止規則，就不算完成。

適用情境：Claude Code 長任務、AI agent 自動化工作流（workflow automation）、多 session 接力、需要 guardrails 防止 agent 無限重試或假裝完成的專案。

## 8. FAQ（常見問題）

### 什麼是 agent loop？
Agent loop 是 AI agent 反覆「觀察 → 決策 → 執行 → 驗證」的迴圈。本 skill 在迴圈外加一層工單閉環：每一步都要對應工單、負責人、期限與證據，避免迴圈空轉或失控。

### 這個 skill 怎麼用在 Claude Code？
把 `SKILL.md` 與 `RULES.md` 放進 Claude Code 可讀到的 skills / 專案目錄，session 啟動時由 `session_start.py` / `inject_rules.py` 冪等注入規則；之後每件工作先建工單、跑 `preflight.py`，`PASS` 才進 queue 執行。

### 工單閉環和一般 TODO 清單有什麼不同？
TODO 只有「要做什麼」；工單閉環還要求負責人、期限、驗收標準、完成證據與停止規則。`DONE` 必須附證據，`STOP` 必須附 blocker 與下一步等誰。

### agent 卡住或驗證一直失敗怎麼辦？
依停止規則：未達重試上限就修正後再跑一步；達上限或缺外部輸入就 `STOP` 回報，不無限重試、不繞過 `guard.py`。

### `preflight.py` 現在有了嗎？
有。`preflight.py` 已加入 repo（起飛前檢查：必填檔案、權限、停止條件、驗收標準）；第 5 節現況表中「尚無此檔」為舊查核記錄，以 repo 檔案清單為準。

### 可以用在 Claude Code 以外的 agent 嗎？
可以。規則本體是 Markdown（`RULES.md` / `SKILL.md`）加 Python 腳本與 `policy.yaml`，不綁特定模型；任何能讀檔、跑腳本的 AI agent 都能照工單閉環運作。

## 9. Topics 說明

本 repo 的 GitHub topics 與其意義：

| Topic | 說明 |
|---|---|
| `agent-loop` | 核心概念：agent 迴圈的工單閉環運作方式 |
| `claude-code` | 主要使用場景：Claude Code skill / 長任務 |
| `ai-agents` | 適用對象：AI agents 自動化工作 |
| `agent-skills` | 形式：可安裝、可注入的 agent skill |
| `workflow-automation` | 用途：工作流自動化與多 session 接力 |
| `guardrails` | 安全邊界：guard、preflight 與停止規則 |

搜尋關鍵字：agent loop、Claude Code skill、工單閉環、closed-loop task tickets、AI agent guardrails、agent workflow automation。
