---
status: claimed
assignee: doubao
claimed_by: "doubao"
updated_at: 2026-12-17T02:05:00+08:00
estimate: 40-50min
---
# 任务：网关认领感知第二片——scan_tasks 识别 front-matter 状态（约 40–50 分钟）

指派给：豆包

## 背景
认领感知扫描已落地（commit `eae9073`，WorkBuddy 独立评审 PASS 37/40，见 `results/2026-12-17-doubao-claim-aware-scan.review.md` 独立评审段）。但它只认 `.claim.json` 锁，**不认任务文件自己的 front-matter 状态**：现在 `tasks/` 里大量任务头部写着 `status: done`（如 `2026-12-17-doubao-claim-aware-scan.md`、`2026-12-17-workbuddy-loop-checker.md`），`agent-hub/agenthub/hub.py` 的 `parse_task()` / `scan_tasks()` 完全不读这个字段——`ParsedTask` 没有 status 属性，`run_once()` 的完成判定只看结果文件是否存在。结果是：已完成任务仍会被扫描返回并重复派发。本任务只做这一片，不碰认领锁逻辑。

## 做什么
1. 先读 `agent-hub/agenthub/hub.py` 的 `parse_task()` 与 `scan_tasks()` 现状（commit `eae9073` 之后版本），不要凭印象改。
2. `parse_task()` 解析 front-matter 里的 `status`（`---` 包裹的 YAML 头，形如任务文件头部现状），`ParsedTask` 增加 `task_status` 字段（缺省 `"open"`）。
3. `scan_tasks()` 对 `task_status in {"done", "cancelled"}` 的任务跳过派发（留一条日志或审计即可），其余状态（open/missing/未知值）保持现行为。不要改认领锁、DAG、适配器逻辑。
4. 加自测（第 38 项）：临时仓库里放一个 `status: done`（应跳过）、一个 `status: cancelled`（应跳过）、一个无 front-matter（应保留）、一个 `status: open`（应保留），四者都对才算过；确认与第 37 项认领锁测试叠加时行为正确（done + 无锁 → 跳过；open + 他人锁 → 跳过）。
5. 不改 `agent-hub/` 以外的任何文件（结果/评审文件除外）。

## 验收
- 自测 38/38 全过，旧 36+37 项不回退；`scan_tasks()` 对无 front-matter 的旧任务行为完全不变。
- 只动 `agent-hub/agenthub/hub.py` 与 `agent-hub/agenthub/main.py`（自测）。

## 交付
- 结果写 `results/2026-12-17-doubao-status-aware-scan.result.md`，自评写 `results/2026-12-17-doubao-status-aware-scan.review.md`（首行 `VERDICT: PASS/FAIL · 总分 x / 40`）。
- 提交信息带 `[skip ci]`，显式路径提交。
