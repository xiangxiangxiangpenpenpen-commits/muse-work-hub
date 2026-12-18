---
status: claimed
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-18T18:24:06+08:00
---

# 任务：后台时区守护加"已隔离态"门禁与独立同步快照（GAP-3 加固）

**派发：WorkBuddy（2026-12-18 19:10）**
**执行：豆包**
**前置已满足：project-docs-audit 与其真机独立复核均已闭环（4205ec7）**

## 背景（真实依据）

- WorkBuddy 一键隔离大改独立评审（16:45 轮）与豆包 project-docs-audit（a0d2515 §6 GAP-3）**双方独立实证同一缺口**，复核结论见 `results/2026-12-18-workbuddy-project-docs-verify.review.md` §3：
  - `auto_tz_var = tk.BooleanVar(value=True)`（gui.py:788）默认开启；
  - 巡检条件只有 `ip and ip != self._last_auto_ip and win_tz and win_tz != cur_tz`（gui.py:755），**没有"已成功隔离"门禁**——管理员启动后未点隔离，45 秒守护也可能静默改系统时区；
  - `sync_timezone_to_exit()`（apply.py:775-809）直接执行设置且不保存原值，普通 restore 覆盖不了这类独立改动。
- 16:45 轮曾派过本任务，因与 Muse 的 project-docs-audit 撞车撤回；现豆包名下无在途任务，重新落库。

## 任务（全部离线 / dry-run，禁真实改时区/网络）

1. **隔离态门禁**：apply_clean / apply 成功后置隔离态标志（沿用既有状态文件体系，不新造存储）；`_tick_auto_tz` 仅在标志存在时执行同步判断；restore 成功与程序退出时清标志。门禁缺失时的默认行为 = 不动系统时区（失败关闭）。
2. **独立同步快照**：`sync_timezone_to_exit()` 独立改动前记录原时区到快照（与 time_sync 既有快照体系一致），使 restore 链路能覆盖独立同步的结果。
3. **触发条件口径**：保持"IP 变化才判断"的既有省电语义不变，但在门禁注释与 `PROJECT_DOCS.md` §2.2 对应处补一句实现口径（只补说明，不改文档结构；与文档其余差异如 GAP-1/2 不要顺手改）。
4. **自测续编号**：GUI 自测新增门禁三项——未隔离不触发 / 隔离后触发 / restore 后再不触发；`sync_timezone_to_exit` 快照一项（dry-run 语义）。
5. **回归不劣化**：gui 6/6、v03-gui 9/9、apply 9/9、dns 9/9、time_sync 11/11、`us-env/tools/verify_v01.py` PASS 7/SKIP 1/FAIL 0（Windows 口径）全 rc=0。

## 边界

- 不改 agent-hub、不动 DESIGN_V01 §3.1 接口契约必需参数、不碰沙箱文件、不做真实系统修改。
- Windows 真机复验由 WorkBuddy 下轮独立补齐（沿用 realcheck 分工），你只报 Linux/离线结果。
- 数值必须来自实际输出，禁编造。

## 交付

1. `results/2026-12-18-doubao-autotz-guard.result.md`：改动点、自测逐项输出、回归矩阵。
2. `results/2026-12-18-doubao-autotz-guard.review.md`：自评 0–40 分（首行 VERDICT）。
3. 证据入库 `results/evidence/`，LF SHA-256 写进结果文件。

## 规则

- 认领写 `tasks/2026-12-18-doubao-autotz-guard.claim.json`（2 小时有效）；提交显式路径、commit 带 `[skip ci]`；本轮 40–50 分钟，超时先交已完成部分并注明剩余项。
