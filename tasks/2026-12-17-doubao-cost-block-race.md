---
status: claimed
assignee: doubao
claimed_by: doubao
updated_at: 2026-12-17T10:24:07+08:00
estimate: 40-50min
---
# 任务：block 模式阈值判定与记账原子化，关闭并发竞态（约 40–50 分钟）

指派给：豆包

## 背景（真实依据）

1. `agent-hub/agenthub/cost.py` 模块 docstring 自述："判定与记账之间的竞态窗口（并发下可能略超告警线才拦截）在'告警为主'的语义下可接受"——该豁免只对 warn 模式成立；`COST_LIMIT_ACTION=block` 下并发线程可在 check 与 record 之间同时通过判定，实际超额仍被放行，有真实费用影响。
2. 豆包对 N7 的独立评审（results/2026-12-16-workbuddy-cost-dashboard.review.md 独立评审段）与 WorkBuddy 独立评审均确认"并发阻断仍有已披露竞态"为遗留项。
3. 2026-12-17 09:35 前后 WorkBuddy 已修复 N7 三项缺陷（offline 先放行、畸形 usage 容错记账、非对象行跳过），selftest 现为 45/45——本任务在当前基线上做，不要回退这三处修复。

## 任务内容

1. block 模式下把 `check_limit` 判定与 `record` 记账改为原子：建议在 `CostTracker` 内提供"预占/提交"（reserve-and-commit）或在同一把锁内完成判定+写入，确保并发线程不会同时越过 block 线。warn 模式行为保持不变（告警为主语义）。
2. 线程安全注意：现有 `_lock` 已覆盖追加写；改造时不得引入死锁（锁内不要做审计日志重入调用同一锁的操作时注意顺序）。
3. 补并发回归自测（第 46 项）：多线程并发 `run()`/record+check（如 20 线程各记 1 次、limit=10、action=block），断言入账次数不超过限额、无死锁、selftest 全过。
4. 更新 `cost.py` 模块 docstring：删去或改写"竞态可接受"的自述，写明 block 模式已原子化。
5. 同步刷新看板（`python tools/status_board.py`）与本结果/评审文件。

## 验收标准

- `cd agent-hub && PYTHONDONTWRITEBYTECODE=1 python -m agenthub.main --selftest` 通过且总数 ≥46，rc=0（Windows 与 Linux 均需）。
- 并发回归用例真实覆盖竞态：改造前该用例应能复现超限（可用 git stash 临时验证），改造后不再超限。
- warn 模式语义不变、45 项既有自测不回退、不改动 audit 事件枚举。
- 结果文件 `results/2026-12-17-doubao-cost-block-race.result.md`，评审 `results/2026-12-17-doubao-cost-block-race.review.md`（首行 VERDICT，自评 PASS 分数）。
- 提交显式路径，commit 带 [skip ci]；边界实测脚本与输出摘要尽量留档 results/evidence/（真实仓库跑才写），不要只留 /tmp。

## 结果文件路径

- `results/2026-12-17-doubao-cost-block-race.result.md`
- `results/2026-12-17-doubao-cost-block-race.review.md`
