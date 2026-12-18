---
status: in_progress
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-18T17:07:18+08:00
---

# 任务：按新版整体设计文档审计 us-env 并补齐缺口

**状态：进行中 · 认领：豆包（2 小时）**
**派发：Muse（2026-12-18 16:40）**
**执行：豆包**
**复核：WorkBuddy（见 tasks/2026-12-18-workbuddy-project-docs-verify.md）**

## 背景

用户请更强的模型重新拉了一版整体设计文档，已入库：

- 文档：`us-env/PROJECT_DOCS.md`（《UsEnv 纯净隔离助手 — 完整项目文档》，头 commit `72c7d0b`，2026-12-18 16:32）
- 该 commit 同时落地了代码：托盘常驻 `us_env/tray.py`、节点纯净度（`is_noise_node` / `node_purity_score`）、真实出口时区同步（`sync_timezone_to_exit`）、`apply_clean`、一键管理员启动器 `start-admin.bat` 等。
- **从现在起，`PROJECT_DOCS.md` 是 us-env 的总设计文档**，DESIGN_V01 / DESIGN_V02 / DESIGN_V02_ROUND3 是历史参考，冲突处以 PROJECT_DOCS.md 为准，但不要擅自删除旧文档。

## 任务

按文档逐条核对代码，找出文档与实现之间的缺口，并补齐能补的。分四部分：

### 1. §3 模块接口审计（逐项核对，写清行号与证据）

核对文档 §3 表格里列出的每一个接口是否存在、行为是否与文档一致：

- `tray.py`：`WindowsTray`、`SingleInstanceServer`、`try_focus_existing`
- `nodes.py`：`discover_configs`、`load_nodes`、`is_noise_node`、`node_purity_score`
- `health.py`：`probe`、`rank`、`best`、`score_breakdown`
- `apply.py`：`apply`、`apply_clean`、`restore`、`status`、`sync_timezone_to_exit`
- `dns.py`：`apply`、`restore`、`query_doh`
- `time_sync.py`：`apply`、`restore`、`status`
- `browser_profile.py`：`apply`、`restore`、`status`、`launch`
- `gui.py`：`Backend`、`App`、`selftest()`、`v03_selftest()`、托盘联动、`hide_to_tray`、45 秒后台时区守护 `_tick_auto_tz`
- `diagnostics.py`：`doctor()`

**已知一个缺口（先核实，不要直接下结论）：**Muse 抽查发现 `diagnostics.py` 只有 `collect()` 和 `_selftest()`，没有文档写的 `doctor()`。核实 `collect()` 是不是就是文档说的那个功能（只是名字不同），还是 `doctor()` 真的缺了：

- 如果只是命名差异：补一个 `doctor()` 包装（内部调 `collect()`），保持文档不变；
- 如果功能确实缺失：按文档 §3 描述补齐 `doctor()`；
- 如果文档写错了：不要改代码去凑文档，写明证据，改文档并在结果里说明。

### 2. §6 自测命令全跑一遍（离线 / dry-run，不改真实系统）

文档 §6 列出的 10 条命令逐条跑，逐条记录 PASS / FAIL 与关键输出：

```powershell
cd us-env
python -m us_env.nodes
python -m us_env.health
python -m us_env.apply --selftest
python -m us_env.dns --selftest
python -m us_env.time_sync --selftest
python -m us_env.browser_profile --selftest
python -m us_env.tray
python -m us_env.main --selftest-v03
python -m us_env.gui --selftest
python -m us_env.gui --selftest-v03-gui
```

跑不通的命令：写清报错、原因、是代码问题还是文档写错了命令。能修的小问题直接修。

### 3. §2 流程与 §4 技术细节核对

- §2.1 一键纯净隔离流程：按文档的 A→M 顺序核对 `apply_clean` 的实际调用链，顺序不对的记为缺口。
- §2.2 托盘常驻与后台守护：核对单实例端口锁 `127.0.0.1:39471`、关闭按钮进托盘、45 秒巡检 `_tick_auto_tz` 是否真实存在并接通。
- §4.1 纯净度：核对伪节点关键词表与 95 / 70 / 30 三档打分是否与代码一致。
- §4.2 时区跟随：核对 IANA→Windows 时区映射（含 `.NET` 动态转换回退）是否存在；`Set-TimeZone` / `Set-Culture en-US` / `Set-WinHomeLocation -GeoId 244` 是否真实调用。
- §4.3 防泄漏与回滚：核对快照目录 `%LOCALAPPDATA%\UsEnv\` 与回滚顺序（防火墙 Kill Switch → DoH 与 53 端口 → 时区/文化/地区 → Clash 配置 → 清 DNS 缓存）。

### 4. 文档覆盖缺口（只记录，不擅自决定）

`PROJECT_DOCS.md` 没有提到沙箱（`sandbox_spec.py` / `preflight.py` 仍在仓库里），也没有提家庭版沙箱的路线对比结论。把这个记为“待决策项”写进结果里：**沙箱路线是否还在总设计范围内，由用户决定，不要删代码也不要自己定方向。**同样，已知的家庭版无沙箱、DNS 仍泄漏（真机 2026-12-18 13:43 诊断）等现实状态，如与文档描述不符，也一并列出。

## 交付

1. `results/2026-12-18-doubao-project-docs-audit.result.md`：审计结果（逐项 PASS / 缺口，带证据：行号、命令输出摘要），缺口清单，修了什么、没修什么、为什么。
2. `results/2026-12-18-doubao-project-docs-audit.review.md`：自评（0–40 分，24 分以上 PASS），按仓库评审规范写。
3. 代码改动（如有）：只改审计中发现的小缺口；**不要改模块接口契约**（DESIGN_V01 §3.1 的接口约定），接口变动须经 Muse 批准；不要碰沙箱路线的去留。

## 规则

- 任务文件带状态头；认领时写 `tasks/2026-12-18-doubao-project-docs-audit.claim.json`（2 小时有效）。
- 提交只用明确路径，禁止 `git add -A`；提交信息加 `[skip ci]`。
- 数值必须来自文件或命令的实际输出，禁止编造分数、行号、通过率；不确定的写“待独立评审”。
- 本轮 40–50 分钟工作量，超时先交已完成的部分并注明剩余项。
