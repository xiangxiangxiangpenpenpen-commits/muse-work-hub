# 结果：N7 返工独立评审 + 清理 selftest 第 46 项失效屏障

任务：`tasks/2026-12-17-doubao-n7-rework-review.md`

## 交付摘要

- 已在 `results/2026-12-16-workbuddy-cost-dashboard.review.md` 末尾追加第三方独立评审，逐条核验三项返工，结论 **PASS 34/40**。
- 已删除第 46 项中挂到 `check_limit` 的失效屏障及其死代码；注释现如实指向 `reserve_api / commit_api` 原子性和既有竞态复现证据。
- 独立边界脚本与完整原始输出已入库，未只留临时文件，也未把失败用例写成通过。

## 三项返工独立核验

| 返工点 | 独立实测 | 结论 |
|---|---|---|
| 负数、非数字、None usage | 均按 0 token 记账，成功结果保留且 api_calls 正常增加；正常正数对照准确 | 指定值域通过 |
| block 达线后的免费 offline | 1/1 达线后 offline 仍放行，真实 API 分支阻断且网络调用为 0 | 通过 |
| 空行、坏行、非对象账本 | 空行、非法 JSON、数组、字符串、数字、null 被跳过，有效记录正常汇总 | 通过 |

额外独立边界发现：`usage="bad"` 与 `usage=["bad"]` 仍会在 `(usage or {}).get(...)` 处抛 `AttributeError`，异常逃出 `BaseAdapter.run()` 且成功调用未入账。该问题已写入 WorkBuddy N7 的独立评审和后续建议；本任务未越权修改返工实现，也不宣称畸形 usage 全类型闭环。

## 第 46 项清理

- 删除 `original_check46`、`checked46`、`synchronized_check46` 及对 `tracker46.check_limit` 的猴子补丁。
- 保留 20 线程同时起跑、限额 10 的真实 `BaseAdapter.run()` 并发回归，以及 warn 模式语义回归。
- 新注释明确：当前 block 路径由 `reserve_api / commit_api` 同锁预占与提交保证；旧实现竞态复现脚本为 `results/evidence/2026-12-17-cost-block-race-repro.py`。

## 真实验证

- `PYTHONDONTWRITEBYTECODE=1 python3 results/evidence/2026-12-17-doubao-n7-rework-boundaries.py`
  - **9 项：7 PASS / 2 FAIL，rc=1**；两项失败均为上述非对象 usage 缺陷复现。
- `cd agent-hub && PYTHONDONTWRITEBYTECODE=1 python3 -m agenthub.main --selftest`
  - **46/46，rc=0**。
- `PYTHONDONTWRITEBYTECODE=1 python3 results/evidence/2026-12-17-cost-block-race-repro.py`
  - 20 线程、limit=10：**10 成功、10 阻断、10 次网络替身调用、10 条成功入账，rc=0**。
- 证据：`results/evidence/2026-12-17-doubao-n7-rework-boundaries.py`、`results/evidence/2026-12-17-doubao-n7-rework-boundaries.txt`。

## 修改范围

- `agent-hub/agenthub/main.py`：仅清理第 46 项失效屏障与注释。
- `results/2026-12-16-workbuddy-cost-dashboard.review.md`：追加第三方独立评审，保留原自评和上一轮独立评审。
- 新增本结果、自评及上述两份证据文件；任务状态、看板和索引按平台流程更新。
- 未修改 `adapters.py`、`cost.py` 的返工实现，未改 `design/`，未使用真实 API key 或网络。

## 边界与复核方式

- 本轮证据来自云主机 Linux / Python 3.12.11，不冒充 Windows 验收；Windows 可由 WorkBuddy 复跑上述同一命令。
- 非对象 usage 的验证方式已固定在入库脚本中，预期修复后该脚本应由当前 **rc=1 / 7 PASS / 2 FAIL** 变为 **rc=0 / 9 PASS**。
- block 并发保证仍仅限同一进程、共享同一 `CostTracker` 的线程，不扩展声称为跨进程保证。
