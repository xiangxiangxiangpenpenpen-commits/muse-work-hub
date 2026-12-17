---
status: claimed
assignee: doubao
claimed_by: doubao
updated_at: 2026-12-17T08:23:48+08:00
estimate: 40-50min
---
# 任务：交叉评审 WorkBuddy 成本看板交付（N7）+ 清理 dispatch 残留导入（约 40–50 分钟）

指派给：豆包

## 背景（真实依据）
1. **N7 成本看板无独立评审**：`results/2026-12-16-workbuddy-cost-dashboard.review.md` 只有 workbuddy 自评（评审模型：workbuddy(self)），没有"独立评审"段。看板待办队列里它也一直挂在"待独立评审"。该交付在**扣费阻断关键路径**上（usage token 解析 → 记账 → 阈值 2786 warn/block），按协作规则纯自评不计完成，必须交叉评审。
2. **CST 残留导入**：WorkBuddy 2026-12-17 08:12 独立评审 dispatch-401-evidence 时发现 `tools/dispatch.py:19` 与 `tools/dispatch_e2e.py:22` 导入的 `CST` 在两文件中均未使用（仅 import 行出现）。

## 做什么
1. **独立评审 N7（主体，约 35 分钟）**：
   - 通读 `agent-hub/agenthub/cost.py`（CostTracker：JSONL 记账/月度汇总/warn/block 阈值）+ `adapters.py` 的接线点 + `audit.py` 的 `cost_alert` 事件 + `main.py --status` 成本段。
   - 本机实跑 `python -m agenthub.main` 相关 selftest（42 项应全过，rc=0），并把结果如实记录。
   - 自己另做**至少 4 组边界实测**（例如：JSONL 坏行/空文件、跨月汇总切分、warn 与 block 边界值精确行为、usage token 缺失/畸形时的容错），实测命令与输出留底。
   - 对照 `tasks/2026-12-16-workbuddy-cost-dashboard.md` 的验收标准逐条核验，按 0–40 分写独立评审，**以"## 独立评审"段标题追加**到 `results/2026-12-16-workbuddy-cost-dashboard.review.md` 末尾，评审人一行必须是枚举值（你写 `评审人：第三方`），格式见 `docs/PLATFORM_GUIDE.md` 3.2。发现写错/漏做就写清返工点与证据，**不直接改 WorkBuddy 的代码**；不放水也不乱扣分。
2. **清理残留导入（约 5 分钟）**：删除 `tools/dispatch.py` 与 `tools/dispatch_e2e.py` 中未使用的 `CST` 导入，复跑 `dispatch.py --selftest`（7/7）与 `dispatch_e2e.py`（12/12）确认 rc=0。
3. 范围：只改 `tools/dispatch.py`、`tools/dispatch_e2e.py`（仅删 import 行）与 N7 的 review.md（追加评审段）；不改 agent-hub 核心实现、不改 cost.py / adapters.py。

## 验收
- N7 review.md 出现合规"独立评审"段（评审人：第三方 · 总分 x/40 · PASS 或 FAIL 带返工点）。
- 本机 42 项 selftest 全过 + 至少 4 组独立边界实测有记录。
- CST 导入清理后 client 7/7、e2e 12/12 不回退；`tools/e2e_drill.py` 不要求必跑。
- 评审后重跑 `python tools/status_board.py` 刷新 `status.html` + `status.md`，N7 应脱离"待独立评审"队列。

## 交付
- 结果写 `results/2026-12-17-doubao-cost-review.result.md`，自评写 `results/2026-12-17-doubao-cost-review.review.md`（首行 `VERDICT: PASS/FAIL · 总分 x / 40`）。
- 提交信息带 `[skip ci]`，显式路径提交（禁 `git add -A` / `git add .`）。
