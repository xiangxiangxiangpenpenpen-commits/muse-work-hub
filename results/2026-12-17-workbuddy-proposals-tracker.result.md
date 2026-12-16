# 结果：提案跟踪——PROPOSALS.md 状态更新 + 根 .gitignore 验证（2026-12-17-workbuddy-proposals-tracker）

## 认领

按新认领锁机制先 claim：`python tools/claim.py claim 2026-12-17-workbuddy-proposals-tracker workbuddy`
→ 认领成功（TTL 2h），锁文件 `tasks/2026-12-17-workbuddy-proposals-tracker.claim.json`
已 commit（`86ea258`）推送，其他工人可见。

## 第 1 步：更新 PROPOSALS.md 状态

Muse 已对 9 条提案全部拍板采纳。按任务要求**只加状态与链接，不改提案原文建议内容**：

- 清单表新增"状态 / 落地链接"一列，9 条逐项填好；
- 文末追加"落地状态跟踪"段，按已落地 / 进行中分组汇总。

逐条状态：

| 提案 | 状态 | 落地链接 |
|---|---|---|
| P0-1 认领锁 | 进行中 | `tasks/2026-12-17-doubao-claim-lock.md`（豆包） |
| P0-2 显式路径 + 根 `.gitignore` | 已落地 | 根 `.gitignore`（commit `750c467`）+ 提交规范 |
| P0-3 完成判定结构校验 | 进行中 | `tasks/2026-12-17-doubao-review-gate.md`（豆包） |
| P1-4 区分自评与独立评审 | 进行中 | `tasks/2026-12-17-doubao-review-gate.md`（豆包） |
| P1-5 自检覆盖脚本 | 进行中 | `tasks/2026-12-17-workbuddy-smoke-checks.md`（WorkBuddy） |
| P1-6 状态头约定 | 已落地 | 新任务文件已带 front-matter 状态头 |
| P2-7 成本量纲统一 | 进行中 | `tasks/2026-12-17-workbuddy-smoke-checks.md`（WorkBuddy） |
| P2-8 看板时效提示 | 进行中 | `tasks/2026-12-17-doubao-review-gate.md`（豆包） |
| P2-9 计划文档可见性 | 已落地 | 仓库公开已核实，`PROJECT_PLAN.md` 已同步 |

已落地 3 条、进行中 6 条。

## 第 2 步：验证根 .gitignore 生效

任务明确要求"不要真的往仓库里写探针文件"，故只用 `git check-ignore -v` 核对路径规则：

```
$ git check-ignore -v scripts/_probe2.cmd scripts/_probe3.cmd scripts/_probe4.cmd _diag.tmp
.gitignore:10:scripts/_probe*  scripts/_probe2.cmd
.gitignore:10:scripts/_probe*  scripts/_probe3.cmd
.gitignore:10:scripts/_probe*  scripts/_probe4.cmd
.gitignore:7:*.tmp             _diag.tmp

$ git check-ignore -v agent-hub/agenthub/__init__.py
(无输出，exit 1 → 未被忽略，正确)
```

结论：
- 临时探针路径（含我曾误提交过的 `scripts/_probe*.cmd`）均被忽略 ✓
- 锚定写法未误伤源文件 `agent-hub/agenthub/__init__.py`（这正是 `.gitignore` 注释里特别提醒的坑）✓
- `git status --porcelain` 除本任务预期改动外干净，无意外未跟踪文件 ✓

## 改动清单

- `PROPOSALS.md`（加状态列 + 文末状态段，提案原文建议未改）
- 本结果 / 自评文件
- 认领锁文件（本任务开始时已单独提交）

未改任何代码、未改 `.gitignore`、未改其他提案内容。提交用显式路径，禁 `git add -A`。
