# 结果：自检覆盖启动脚本 + 成本量纲统一（2026-12-17-workbuddy-smoke-checks）

## 认领

`python tools/claim.py claim 2026-12-17-workbuddy-smoke-checks workbuddy` → 成功（TTL 2h），
锁文件已 commit（`86ea258`）推送。

## 第 1 项：selftest 覆盖 `scripts/*.cmd`

在 `agent-hub/agenthub/main.py` 的 `cmd_selftest()` 末尾新增两个用例（编号 35、36），
总数 34 → 36：

- **用例 35（%VAR% 闭合）**：遍历 `scripts/*.cmd`，用正则
  `r"%[A-Za-z_][A-Za-z0-9_]*(?=[\"'\s]|$)"` 抓未闭合变量（形如 `%HUB_DIR"` 漏尾部 `%`）。
  当前 `start-resident.cmd` 全过；反向验证确认该正则能抓到我上次踩的真实 typo：
  - 坏写法 `cd /d "%HUB_DIR"` → 命中 `['%HUB_DIR']` ✓
  - 正确写法 `cd /d "%HUB_DIR%"` → 空 ✓
  - `%~dp0`（`~` 开头）不会误报 ✓
- **用例 36（关键命令存在）**：断言 `start-resident.cmd` 含 `cd /d`、`%HUB_DIR%` 目标、
  `python -m agenthub.main` 启动命令、`goto` 重启循环、基本批处理结构。

验证：
```
$ python -m agenthub.main --selftest
  [35/36] 启动脚本 %VAR% 闭合 OK
  [36/36] 启动脚本关键命令   OK
=== 自检通过 36/36 ===
```

## 第 2 项：评审标准加"是否实测"

`docs/PLATFORM_GUIDE.md` §3.2 评审打分段后追加"实测要求（P1-5）"：
- 涉及启动脚本 / CLI / 开机自启的任务，交付必须附真实环境冒烟记录（写进 `.result.md`）；
- "代码与文档已交付"≠"已实测可用"；"是否实测"计入正确性项，未实测不得给该项满分；
- 附反面案例（常驻运行器 37/40 但没跑过、selftest 当时漏检脚本）与本次补强结果（36/36）。

只改了评审相关段落，未动指南其他内容。

## 第 3 项：成本量纲统一（P2-7）

- `design/05-cost-model.md` §3 结论后补"量纲说明（P2-7）"：明确 2438/2786 的单位是
  **任务/月**（推导口径），而 `cost.py` 告警线按**调用次数/月**计（每任务执行+评审约 2 次），
  故 2786 次/月 ≈ 1393 任务/月，落在口径 A/B 安全内侧；`COST_MONTHLY_LIMIT` 单位是
  "调用次数/月"非"任务/月"。
- `agent-hub/.env.example` 第 52-54 行把单位标注提到最醒目位置：
  "月度告警线，单位=调用次数/月（不是任务/月！）"，保留原有换算说明。

## 回归验证

- `--selftest` **36/36** 全过 ✓
- `--status` 正常，成本段显示"告警线：2786 次/月"、评审线 24/40 ✓
- 临时空仓库 `--once` 冒烟：无 pull、无 commit、tasks 为空，正常退出 ✓

## 改动清单

`agent-hub/agenthub/main.py`、`docs/PLATFORM_GUIDE.md`、`design/05-cost-model.md`、
`agent-hub/.env.example`、本结果/自评文件；锁文件已 release。
提交用显式路径，带 `[skip ci]`。未改网关核心调度逻辑。
