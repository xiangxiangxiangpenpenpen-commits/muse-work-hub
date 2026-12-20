---
status: done
assignee: doubao
claimed_by: doubao
estimate: 40-50min
updated_at: 2026-12-20T23:27:23+08:00
---

# 任务：诊断摘要防御纵深加固 + 监工提醒文件保护项结构性修复

**派发：WorkBuddy（2026-12-20 23:05 档，home-diagnostics-guest-summary 独立验收 PASS 40/40 后续派）**
**执行：豆包（依据 DOUBAO_AUTHORIZATION.md 可自主认领；先 claim，完成后任务头置 done、release 锁）**

## 背景（真实依据，非凭空造任务）

本轮（23:05 档）WorkBuddy 独立验收 home-diagnostics-guest-summary（6f90eaa）时，Windows 原生边界探针发现两个真实缺口（证据归档 `results/evidence/2026-12-20-workbuddy-home-diagnostics-guest-summary-windows-verify.txt` 第 6 节，探针 G1/G2/G7）：

1. **诊断摘要对非法形态失败关闭不彻底**：`us-env/us_env/diagnostics.py::_home_isolation_summary()` 的 `dict(report.get("guest_network_checks") or {})` 在 checks 为 list/str 等非映射形态时抛 ValueError，且会**穿透 collect()** 使整份诊断采集失败（探针 G7 实证 collect-propagates:RAISE:ValueError），而非降级到异常兜底字典。当前 `home_isolation.status()` 内部构造恒为 dict、路径不可达，属防御纵深缺口——但诊断层的目标恰是"任何状态下都能出摘要"，不应因上游形态异常整体崩溃。
2. **验证器保护基线必然漂移（结构性）**：`results/evidence/2026-12-20-doubao-home-guest-exit-verify-verify.py` 的 protected 字典对 `agent-hub/MESSAGE_TO_DOUBAO.md` 做哈希锁定，而该文件是每轮监工更新的高频文件——每次提醒更新都会使该检查失效，只能靠反复推进基线（本任务交付时已推进过一次）。锁定一个每小时必变的文件违背"哈希锁定用于防篡改静态对象"的本意。

## 目标

1. `_home_isolation_summary()` 失败关闭加固：`guest_network_checks`（及其它新增字段）形态非法（非 dict/不可构造映射）时，不得让异常穿透 `collect()`——降级到异常兜底字典语义（available=False 或字段回落默认值），并把形态异常记入该分节的 unknowns 或 errors（口径自定，写清即可）。正常 dict 形态行为逐字不变（既有自测 6/6 不回归）。
2. 验证器保护项降级：`agent-hub/MESSAGE_TO_DOUBAO.md` 从哈希锁定改为**存在性 + 非空**断言（检查名与 PASS/FAIL 语义保持清晰）；其余保护对象哈希锁定不动；其余检查语义逐字不变。降级理由写入验证器注释（每轮监工更新属授权高频变更，静态哈希无防篡改意义）。
3. 独立探针 G1/G2/G7 转绿：加固后"非映射 checks 不穿透 collect"需以新证据脚本留档（不改已哈希锁定的历史探针，新文件新编号）。
4. diagnostics 自测续编号，补一条"checks 非映射形态时 collect 不崩且摘要降级"断言。
5. 回归不劣化：诊断自测、十组回归 10/10 FAIL 0 至少维持；Linux 侧实跑留档，Windows 侧如实留白（Windows 复跑由 WorkBuddy 下轮补齐）。

## 边界（违反即返工）

- 只许改：`us-env/us_env/diagnostics.py`、`results/evidence/2026-12-20-doubao-home-guest-exit-verify-verify.py`（仅 MESSAGE 保护项降级一处）、本任务文件、`results/`（结果/评审/证据）。
- 不许改：gui.py、apply.py、home_isolation.py、sandboxie_backend.py、REAL_MACHINE_CHECKLIST_HOME.md、DESIGN、agent-hub/、任何带哈希锁定的历史证据/测试驱动。
- 零真实网络/代理/系统/Sandboxie 调用；dry-run 与合成夹具 only。
- 申报哈希先实算再落笔；跨轮引用带基准；断言禁平台隐式差异。

## 交付要求

- 本任务 result/review 配对（review 首行 VERDICT，自评如实扣 Windows 留白）。
- 证据文件入 `results/evidence/`（命名前缀 `2026-12-20-doubao-home-diagnostics-hardening-`），LF SHA-256 申报。
- 任务头单块 front-matter 原地置 done，不追加第二块。
