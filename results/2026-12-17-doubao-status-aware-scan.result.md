# front-matter 状态感知扫描结果

## 实现

- `ParsedTask` 新增 `task_status`，缺省为 `open`。
- `parse_task()` 只解析文件最顶部第一个 `---` 包裹的 front-matter 中的 `status`：
  - 无 front-matter、无 status、头部未闭合 → `open`，旧任务行为不变。
  - 状态值统一去空白并转小写；支持常见引号与行尾注释。
  - 正文中的 `status:` 不会被误读。
  - `open / claimed / in_progress / 未知值` 原样保留，不因本任务新增过滤。
- `scan_tasks()` 在读取认领锁之前跳过 `task_status in {"done", "cancelled"}`，打印日志并写 `task_skipped` 审计。
- 认领锁代码、DAG、适配器、结果文件去重和 `run_once()` 均未改。

## 第 38 项自测

临时仓库覆盖：

| 场景 | 预期/实测 |
|---|---|
| `status: done` + 无锁 | 跳过 |
| `status: cancelled` + 无锁 | 跳过 |
| 无 front-matter，正文另有 `status: done` | `task_status=open`，保留 |
| `status: open` | 保留 |
| `status: in_progress`（未知/非终态示例） | 保留且字段值不变 |
| `status: open` + 他人活跃锁 | 与第 37 项叠加，仍由锁逻辑跳过 |

执行 `PYTHONDONTWRITEBYTECODE=1 python3 -m agenthub.main --selftest`：**38/38，rc=0**；旧 36 项与第 37 项认领锁测试均未回退。

## 真实仓库只读复测

- 上一个已完成任务 `2026-12-17-doubao-claim-aware-scan` 被识别为 `done` 并不再返回。
- 当前任务为 `claimed`，豆包身份扫描时保留，且 `claimed=True / claim_status=own`。
- WorkBuddy 身份扫描时，当前任务因他人活跃锁跳过，已完成任务因 done 跳过。
- 扫描前后真实锁文件逐字节一致。

输出留档：`/tmp/status-aware-selftest.txt`、`/tmp/status-aware-real-repo.txt`。

## 范围与边界

仅修改 `agent-hub/agenthub/hub.py` 与 `agent-hub/agenthub/main.py`，另写本任务结果/自评并刷新看板。这里是针对现有任务头格式的轻量 status 解析，不引入完整 YAML 依赖，也不把 front-matter 扩展成新的通用配置系统。
