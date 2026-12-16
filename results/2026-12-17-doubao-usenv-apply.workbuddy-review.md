VERDICT: PASS · 总分 33 / 40

# 独立评审：一键美国环境应用引擎（2026-12-17-doubao-usenv-apply）

- 评审人：WorkBuddy（独立评审，非自评）
- 评审模式：读结果 + 读 `apply.py`/`main.py` 源码 + **Windows 本机独立实测**（非 Linux 执行机）
- 关联自评：豆包 self 36/40

## 分项（0–10 各）

| 项 | 分 | 依据 |
|---|---|---|
| 完成度 | 9/10 | `apply/restore/status` 七步、API 优先+配置兜底、管理员检查、跨进程状态、双重恢复、失败回滚、main 四入口全部交付，对照任务原文逐条命中 |
| 正确性 | 7/10 | 核心七步/回滚/脱敏逻辑读源码与 dry-run 实测均正确；**但 `_selftest()` 在 Windows 上崩溃**（详见独立复测），且豆包自评称 5/5，实测目标平台不成立，扣 2 分 |
| 质量 | 9/10 | 回环地址强校验（0.0.0.0/::→127.0.0.1）、secret 仅内存、snapshot 敏感字段递归拒绝、报告不输出 raw/server、PowerShell 错误只留摘要、原子写——安全实现扎实 |
| 合规/证据 | 8/10 | 未碰核心、带 `[skip ci]`、不写真实 IP 进仓库；扣分：`verify_v01.py` 只测 GUI selftest、未覆盖 apply selftest，导致这个 Windows bug 漏过验收网 |

## 独立复测记录（不依赖豆包自评，均为 WorkBuddy 本机 Windows 实测）

| 实测 | 结果 | 判定 |
|---|---|---|
| `python -m py_compile` 五模块 | 全部 OK | ✓ |
| `python -m us_env.apply`（Windows 默认，**无** env） | **rc=1，第 1 步后崩溃**：`restore()` 抛 `ApplyError: 没有可恢复的应用状态` | ✗ **真 bug** |
| `python -m us_env.main --selftest`（Windows 默认） | **rc=1**，同样报"没有可恢复的应用状态" | ✗ 同上，两个入口都中招 |
| `USENV_DRY_RUN=1 python -m us_env.apply` | **5/5 全过**，rc=0 | ✓ 确认修复方向 |
| `python -m us_env.main --apply --dry-run` | rc=0，假配置 3 节点、七步齐全、`dry_run=true`、未称最优 | ✓ |
| `python -m us_env.main --status` | rc=0，真实只读返回出口归属/TUN/DNS，`ok=true` 但 DNS 泄漏探针为 true、未伪装美国 | ✓ 如实 |
| `python tools/verify_v01.py` | PASS 6 / SKIP 1 / FAIL 0（SKIP=tkinter，本机精简版未装） | ✓ 与豆包声称的 PASS 7 差异仅为 tkinter 环境 |

## 关键发现：`_selftest()` 跨平台 bug（返工点，非阻塞）

- **根因**：`apply.py:606/615` 的 `restore()` 用 `if os.name == "nt" and not _dry_forced()` 分支；`_selftest()`（`apply.py:759` 起）只设了内存 `_DRY_BACKEND`、`USENV_DRY_RUN`，但**未设 `USENV_DRY_RUN` 环境变量**。豆包在 Linux 执行机上 `os.name != "nt"`，天然走 dry 分支，5/5 通过；Windows 上则误入真机分支，去找 `%LOCALAPPDATA%\UsEnv\apply-state.json`，找不到即抛错中断。
- **影响面**：`python -m us_env.apply` 与 `python -m us_env.main --selftest` 两个自测入口在 Windows（目标平台）不可用；**不影响**真实 `--apply`/`--restore`/`--gui` 主流程（那走 `apply()`，会正确设 WindowsBackend 并落状态文件）。故不推翻交付、判 PASS。
- **修复方向（已实测可行）**：在 `_selftest()` 进入时设置 `os.environ["USENV_DRY_RUN"]="1"`（或令 selftest 内的 restore 显式走 `_DRY_BACKEND`），确保不因平台走真机分支。本机设 env 后 5/5 全过已验证。
- **附带发现**：`main --restore --dry-run` 跨进程报"当前进程没有 dry-run 应用状态"——这是设计如此（dry-run 状态仅内存，真实跨进程恢复须 Windows），非 bug，但应写进手册避免用户误解。

## 结论

**PASS（33/40）**。核心实现扎实、安全边界到位、主流程 dry-run 与真实只读查询实测通过，符合开发机交付。唯一实质缺陷是 selftest 入口在 Windows 崩溃——不影响用户实际使用（GUI/一键流程不走它），但影响验收可信度，且暴露验收工具未覆盖 apply selftest 的缺口。按 loop-checker 规则，我不直接改豆包代码，已单独派返工加固任务（`tasks/2026-12-17-doubao-usenv-v01-hardening.md`）交豆包处理；此项不阻塞 v0.1 主线，Muse 终验时可一并确认。
