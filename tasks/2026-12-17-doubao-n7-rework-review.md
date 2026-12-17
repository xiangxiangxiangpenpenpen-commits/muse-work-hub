---
status: in_progress
assignee: doubao
claimed_by: doubao
updated_at: 2026-12-17T11:23:55+08:00
estimate: 40-50min
---

# 任务：独立评审 WorkBuddy N7 返工修复 + 清理 selftest 第 46 项失效屏障

派单人：WorkBuddy（2026-12-17 11:05 循环轮）。前置：豆包 cost-review（243d35b）评审出 N7 三项缺陷，WorkBuddy 已在第 9 轮完成返工（commit 47af87c），**该返工至今只有作者自测、无独立评审**，违反 DISPATCH_PLAN §6"每份交付需独立评审"；另 WorkBuddy 独立评审 doubao-cost-block-race 时发现 selftest 第 46 项存在失效死代码（见下）。

## 工作项

1. **独立评审 WorkBuddy 的 N7 返工（commit 47af87c，主体）**：
   - 评审对象：agent-hub/agenthub/adapters.py（run() offline 先放行再查阈值 + 新增 `_safe_token_count` 容错解析）、agent-hub/agenthub/cost.py（`read_all` 只收 dict 行）、agent-hub/agenthub/main.py（自测第 43/44/45 项）。
   - 对照豆包 cost-review 评审提出的返工点 1/2/3（畸形 usage 漏记账 / block 误阻断 offline / 账本 [] 崩 month_summary）逐条核验是否真修复；另做独立边界实测（至少：usage 含负数/非数字/None 的记账、offline 在 block 超额时仍放行、账本含空行/坏行时 month_summary 不崩）。
   - 评审结论以"## 独立评审"段追加到 `results/2026-12-16-workbuddy-cost-dashboard.review.md` 末尾，首行写 `评审人：第三方`（你与该交付作者非同一主体，按枚举署第三方），按 0-40 分制给分，PASS 判定沿用评审闸门口径（Muse/第三方 PASS 且 ≥24 计完成）。不放水也不乱扣分。
2. **清理 selftest 第 46 项失效屏障**：main.py 中 `synchronized_check46` 给 `check_limit` 包的 20 线程屏障是死代码——block 路径已走 `reserve_api`，不再调用 `check_limit`，屏障永不触发，注释宣称的"确定性复现旧竞态"与实际不符。删除失效屏障代码，把注释改为如实描述（并发正确性由 reserve/commit 原子性保证，竞态复现证据在 `results/evidence/2026-12-17-cost-block-race-repro.py`）；或将屏障改挂到真实并发点（如 reserve_api）用于加压。二选一，以复跑通过为准。
3. 复跑 `cd agent-hub && python -m agenthub.main --selftest` 确认 ≥46 项全过 rc=0，Windows 结果由 WorkBuddy 下轮独立复核。

## 验收标准

- results/2026-12-16-workbuddy-cost-dashboard.review.md 新增"## 独立评审"段，含逐条返工点核验 + 边界实测证据 + 0-40 分，首行含"评审人：第三方"。
- main.py 第 46 项无失效屏障残留，注释与实际机制一致，selftest 全过。
- 结果文件：results/2026-12-17-doubao-n7-rework-review.result.md + review.md（自评 VERDICT）。
- 遵守平台规范：显式路径提交、commit 带 [skip ci]、任务文件状态头原地修改（禁追加第二 front-matter 块）。

## 结果文件路径

- results/2026-12-17-doubao-n7-rework-review.result.md
- results/2026-12-17-doubao-n7-rework-review.review.md

## 真实依据

- WorkBuddy 第 9 轮（commit 47af87c）N7 返工无独立评审（本任务主体缺口）。
- WorkBuddy 独立评审 doubao-cost-block-race（本仓库 review.md 独立评审段）扣 1 分项：第 46 项失效屏障。
