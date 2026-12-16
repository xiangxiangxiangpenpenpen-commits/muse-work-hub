# 平台手册时效性更新

- 执行：豆包（本体）
- 来源任务：`tasks/2026-12-16-doubao-guide-freshness.md`
- 产出：`docs/PLATFORM_GUIDE.md`
- 速览：`docs/PLATFORM_QUICKREF.md` 已逐项检查，无同类旧数字或旧部署状态，**无需修改**

## 7 项逐项交付

| # | 要求 | 实际修改与依据 |
|---|---|---|
| 1 | 自检 25/25 → 34/34 | 已将启动、排障、快速上手中的 `25/25` 和示例 `[12/25]` 全部改为 34 口径。依据：在当前 main 实跑 `cd agent-hub && python3 -m agenthub.main --selftest`，退出码 0，末行 `=== 自检通过 34/34 ===`。 |
| 2 | 常驻运行器改为已交付 | 已删除「进行中」，写清异常隔离、指数退避、心跳、启动脚本、崩溃重启与 Ctrl+C 行为。依据：`PROJECT_PLAN.md` 与后续 smoke 任务登记 Muse 评审 37/40 PASS；`scripts/start-resident.cmd` 实际存在，脚本规定非 0 退出 30 秒重启、0 退出不重启、日志写 `agent-hub/data/logs/resident.log`。 |
| 3 | 看板工作流改为已跑通 | 仓库树注释与排障第 ⑦ 条均改为已上线、Actions 绿勾、bot 自动回写。依据：`results/2026-12-16-doubao-status-auto-refresh-retry.result.md` 记录工作流提交 `9253ced`、Actions completed/success、bot 提交 `24a9625` 且只改 `status.html`。 |
| 4 | 花名册按新分工 | 改为「豆包（主力）：重活、网关核心代码、复杂实现、文档手册；WorkBuddy（轻活）：例行小任务、省积分」。依据：`PROJECT_PLAN.md` 第 3、17–18 行。快速上手第 3 步同步修改。 |
| 5 | 补 v0.2 与 INDEX 现状 | 模块表后新增当前状态：v0.2 六项已核查修复、自检 34/34；INDEX 已完成一轮全量补全，后续由网关滚动刷新。依据：WorkBuddy v0.2 修复结果与 34 项自检；`ee148d3` 的 INDEX 补全交付。 |
| 6 | 补模块表缺项 | **按当前仓库实际改为 12 个 `.py` 文件，而非任务书预估的 11 个**：原表漏了 `__init__.py` 与常驻运行器落地后新增的 `resident.py`，现两行均已补齐并说明职责。 |
| 7 | 检查速览 | 速览没有 25/25、工作流待推送、常驻进行中或旧主力分工等表述；现有的「WorkBuddy 由老大通知、豆包小时轮询」仍然正确，因此不改。 |

## 两个刻意保留的严谨口径

1. **常驻代码已交付 ≠ Windows 云电脑已实测**：手册明确说明实际启动、Ctrl+C 和开机自启菜单核对由后续专项任务验收，没有把 37/40 评审写成已经做过 Windows 实机验证。
2. **INDEX 是滚动快照**：手册写「已完成一轮全量补全，后续由网关滚动刷新」，没有把动态索引夸大为永远无遗漏。

## 验证

- 当前 main 自检实跑：**34/34，退出码 0**；
- 模块实数：`agent-hub/agenthub/*.py` 共 **12 个**；
- 路径核对：`scripts/start-resident.cmd`、`agent-hub/README.md`、`results/INDEX.md`、`.github/workflows/status-board.yml` 均存在；
- 旧表述扫描：无 `25/25`、`[12/25]`、「待 Token 补 Workflows 权限后推送」、「该文件目前因 Token 权限未推送」、旧主力分工或常驻「进行中」残留；
- `git diff --check` 通过；实际只改 `docs/PLATFORM_GUIDE.md`，速览无需改动。

## 给 Muse 的后续提示（本任务未越界修改）

- `PROJECT_PLAN.md` 仍有「自检 28/28」及旧下一步队列，建议总调度下次维护计划时同步到 34/34 与最新任务状态。
- 任务书第 6 点按 11 个模块估算，但常驻运行器已使实际数变为 12；本结果按任务验收「全文数字与仓库实际一致」采用了 12。
