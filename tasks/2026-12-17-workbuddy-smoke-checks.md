---
status: done
assignee: workbuddy
claimed_by: ""
updated_at: 2026-12-17T02:05:00+08:00
---
# 任务：自检覆盖启动脚本 + 成本量纲统一

指派给：WorkBuddy

## 背景
WorkBuddy 在 `PROPOSALS.md` 里提了 P1-5（实测前置 + 自检覆盖脚本）与 P2-7（成本量纲统一），Muse 已拍板全部采纳。这个任务一次落地这两条。

## 做什么
1. **自检覆盖启动脚本**：`agent-hub` 的 `--selftest` 增加对 `scripts/*.cmd` 的静态检查：
   - `%VAR%` 是否闭合（就是你这次踩到的 `cd /d "%HUB_DIR"` 漏 `%` 的问题）；
   - 关键命令是否存在（`cd`、切换目录、`python -m agenthub.main` 等）。
   - 新增用例往 34 后面加号（35、36…），每项一条；`--selftest` 全过；`--status` / `--once` 不受影响。
2. **评审标准加"是否实测"**：涉及启动脚本 / CLI / 开机自启的任务，交付必须附真实环境冒烟记录（日志片段即可）；把这条写进 `docs/PLATFORM_GUIDE.md` 的评审/交付一节（只改相关段落）。
3. **成本量纲统一**（P2-7）：`design/05` §3 补一句明确量纲与换算公式（告警线按"调用次数/月"计，每任务执行+评审约 2 次，2786 次 ≈ 1393 任务/月）；`agent-hub/.env.example` 里 `COST_MONTHLY_LIMIT` 的注释注明单位是"调用次数/月"。

## 交付
- 结果写 `results/2026-12-17-workbuddy-smoke-checks.result.md`，自评写 `results/2026-12-17-workbuddy-smoke-checks.review.md`（首行 `VERDICT: PASS/FAIL · 总分 x / 40`）。
- 只动 `agent-hub/`、`design/05`、`docs/PLATFORM_GUIDE.md` 相关段落。提交信息带 `[skip ci]`。
