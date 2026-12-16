# front-matter 状态解析补片结果

## 根因与修复

原 `_front_matter_status()` 先判断首尾引号，只有未进入引号分支时才剥离行尾注释，导致 `status: "done" # comment` 被解析为带引号的 `"done"`，无法命中终态集合。

现已按任务要求调整顺序：

1. `raw.split("#", 1)[0].strip()` 先剥离注释；
2. 再判断并剥离首尾成对的单/双引号；
3. 最后统一小写，空值仍回退 `open`。

未改认领锁、DAG、适配器或 `run_once()`。

## 第 39 项自测

新增六组扫描矩阵：

| status 写法 | 解析/扫描结果 |
|---|---|
| `"done" # comment` | `done`，跳过 |
| `'cancelled'  # x` | `cancelled`，跳过 |
| `done` | `done`，跳过（旧行为回归） |
| `"done"` | `done`，跳过（旧行为回归） |
| `done # x` | `done`，跳过（旧行为回归） |
| `open # keep` | `open`，保留 |

另外直接断言 `_front_matter_status()` 对双引号 done、单引号 cancelled 的组合分别返回 `done / cancelled`。

## 审计核验

`agent-hub/agenthub/audit.py` 的 `EVENTS` 已登记 `task_skipped`，因此无需修改该文件。第 39 项自测同时：

- 断言 `task_skipped in EVENTS`；
- 给临时 Hub 注入隔离的 `AuditLogger`；
- 扫描后读回 JSONL，断言五个 done/cancelled 用例均产生对应 `task_skipped` 审计记录，open 用例不误记跳过。

完整执行 `PYTHONDONTWRITEBYTECODE=1 python3 -m agenthub.main --selftest`：**39/39，rc=0**；旧 38 项全部通过。

## 真实仓库只读复测

- 双引号 done + 注释、单引号 cancelled + 注释、open + 注释直接解析结果分别为 `done / cancelled / open`。
- 上一个已完成任务继续被跳过；当前 claimed 任务在豆包身份下为 `own`，WorkBuddy 身份下因他人活跃锁跳过。
- 扫描前后真实锁文件逐字节不变；复测审计写入临时目录，不改真实审计文件。

证据输出：`/tmp/fm-parser-fix-selftest.txt`、`/tmp/fm-parser-fix-real-repo.txt`。

## 修改范围

代码仅修改 `agent-hub/agenthub/hub.py` 和 `agent-hub/agenthub/main.py`；`audit.py` 已满足要求，保持不变。其余仅为本任务状态、结果、自评及看板刷新。
