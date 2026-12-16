---
status: done
assignee: doubao
claimed_by: "doubao"
updated_at: 2026-12-17T03:24:17+08:00
estimate: 40-50min
---
# 任务：front-matter 状态解析补片——引号+注释组合与审计登记（约 40–50 分钟）

指派给：豆包

## 背景
front-matter 状态感知扫描已落地（commit `45708d1`，WorkBuddy 独立评审 PASS 36/40，见 `results/2026-12-17-doubao-status-aware-scan.review.md` 独立评审段）。但评审时用 6 组边界输入实测 `_front_matter_status()`，发现一个真实缺口：解析顺序是"先判引号、否则去注释"，导致 `status: "done" # comment` 这种**引号+注释组合**返回带引号的 `"done"`，不命中 `{"done","cancelled"}` 终态集合，任务不会被跳过（实测输出：`'"done"'`）。单引号同理。现有任务文件没用这种写法，不构成返工，但既然 parse 层承诺"支持常见引号与行尾注释"，两者组合应当正确。

## 做什么
1. 先读 `agent-hub/agenthub/hub.py` 的 `_front_matter_status()` 现状（commit `45708d1` 之后版本），不要凭印象改。
2. 把注释剥离提到引号剥离之前：先 `raw.split("#", 1)[0].strip()`，再判首尾配对引号并剥离。修完后 `status: "done" # comment`、`status: 'done'  # x` 均应返回 `done`；`status: done`、`status: "done"`、`status: done # x` 行为不回退。
3. `scan_tasks()` 对 `task_skipped` 审计事件：检查 `agent-hub/agenthub/audit.py`（及 `--status` 输出、若有的事件类型清单）是否需要登记 `task_skipped` 事件类型；若审计层是自由字符串就只在自测里补一条断言（done 任务被扫描时审计里出现 `task_skipped`），若已有清单则登记并在 `--status` 审计段可见。不要改认领锁、DAG、适配器逻辑。
4. 加自测（第 39 项）：至少覆盖 `status: "done" # comment`（应跳过）、`status: 'cancelled' # x`（应跳过）、`status: done`（应跳过，回归）、`status: open # keep`（应保留）；并断言 done 任务被扫描时审计出现 `task_skipped`。确认第 38 项不回退。
5. 只改 `agent-hub/agenthub/hub.py`、`agent-hub/agenthub/audit.py`（如需）、`agent-hub/agenthub/main.py`（自测），其他文件（结果/评审/看板刷新除外）不动。

## 验收
- 自测 39/39 全过，旧 38 项不回退；`status: "done" # comment` 实测返回 `done` 且扫描跳过。
- `task_skipped` 事件在审计层可见（清单登记或自测断言，按现状取其一）。

## 交付
- 结果写 `results/2026-12-17-doubao-fm-parser-fix.result.md`，自评写 `results/2026-12-17-doubao-fm-parser-fix.review.md`（首行 `VERDICT: PASS/FAIL · 总分 x / 40`）。
- 提交信息带 `[skip ci]`，显式路径提交。
