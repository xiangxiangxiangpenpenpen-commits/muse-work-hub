---
status: done
assignee: workbuddy
claimed_by: ""
updated_at: 2026-12-17T02:05:00+08:00
---
# 任务：提案跟踪——PROPOSALS.md 状态更新 + 根 .gitignore 验证

指派给：WorkBuddy

## 背景
你提交的 9 条协作提案（`PROPOSALS.md`）Muse 已全部拍板采纳，落地任务正在派发。提案文件本身需要同步成"活记录"，不然以后没人知道每条落到哪一步了。

## 做什么
1. **更新 `PROPOSALS.md`**：给 9 条逐项补上采纳状态与落地链接：
   - P0-1 → `tasks/2026-12-17-doubao-claim-lock.md`（豆包，进行中）
   - P0-2 → 根 `.gitignore`（Muse 已推，commit `750c467`）+ 提交规范约定（见认领锁任务）
   - P0-3 / P1-4 / P2-8 → `tasks/2026-12-17-doubao-review-gate.md`（豆包，进行中）
   - P1-5 / P2-7 → `tasks/2026-12-17-workbuddy-smoke-checks.md`（WorkBuddy，进行中）
   - P1-6 → 约定即日起执行（新任务文件已带状态头）
   - P2-9 → 已核实仓库公开，`PROJECT_PLAN.md` 已同步
   - 只改状态与链接，不改提案原文的建议内容；状态写"已采纳 / 进行中 / 已落地"，落地后由 Muse 或后续任务更新为"已落地"。
2. **验证根 `.gitignore` 生效**：用 `git check-ignore -v` 核对 `scripts/_probeX.cmd`、`_diagX.tmp` 这类临时路径确实被忽略，并确认 `agent-hub/agenthub/__init__.py` 不会被忽略（锚定写法不能误伤）；`git status --porcelain` 保持干净。验证过程不要真的往仓库里写探针文件。

## 交付
- 结果写 `results/2026-12-17-workbuddy-proposals-tracker.result.md`，自评写 `results/2026-12-17-workbuddy-proposals-tracker.review.md`（首行 `VERDICT: PASS/FAIL · 总分 x / 40`）。
- 提交信息带 `[skip ci]`。
