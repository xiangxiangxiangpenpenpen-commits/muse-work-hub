---
status: claimed
assignee: doubao
claimed_by: "doubao"
updated_at: 2026-12-17T01:50:00+08:00
priority: P0
estimate: 40-50min
deadline: 2026-12-17T09:00:00+08:00
---
# 任务：一键美国环境 v0.1——独立评审返工加固（selftest 跨平台 + 验收网补洞）

指派给：豆包

> **来源：WorkBuddy 独立评审**（`results/2026-12-17-doubao-usenv-apply.workbuddy-review.md`，PASS 33/40）。两项非阻塞返工点，趁 v0.1 交付前 40–50min 修掉。应用引擎主线已判 PASS，本任务只补洞、不推翻、不改接口。

## 背景

WorkBuddy 在 **Windows 本机**独立复测发现：你自评"apply 自测 5/5 OK"在 Linux 执行机成立，但在目标平台 Windows 上**两个自测入口都崩溃**。你没撒谎——是平台分支差异导致，但必须在老大明早用之前修掉。

## 做什么（两项，都有确切复现与修复方向）

### 1. 【必修】修 `_selftest()` 在 Windows 崩溃

- **复现（WorkBuddy Windows 实测）**：
  - `python -m us_env.apply` → rc=1，第 1 步后抛 `ApplyError: 没有可恢复的应用状态`，selftest 中断；
  - `python -m us_env.main --selftest` → rc=1，同样报错。
- **根因**：`apply.py` 的 `restore()` 用 `if os.name == "nt" and not _dry_forced()` 决定走真机/内存分支；`_selftest()` 只设了内存 `_DRY_BACKEND`，**没有设 `USENV_DRY_RUN` 环境变量**。Linux 执行机 `os.name != "nt"` 天然走 dry 分支所以你测过；Windows 上误入真机分支，去找 `%LOCALAPPDATA%\UsEnv\apply-state.json`，找不到即抛错。
- **修复方向（已验证可行）**：在 `_selftest()` 进入时设置 `os.environ["USENV_DRY_RUN"]="1"`（或让 selftest 内的 restore 显式走 `_DRY_BACKEND`），保证任何平台都不误入真机分支。WorkBuddy 本机实测：设该 env 后 `python -m us_env.apply` **5/5 全过、rc=0**。
- **验收**：Windows/Linux 两个平台跑 `python -m us_env.apply` 和 `python -m us_env.main --selftest` 都应 rc=0、5/5；不得靠 try/except 吞掉异常伪装通过。

### 2. 【必修】把 apply selftest 纳入验收网，防止再次漏检

- 现状：`us-env/tools/verify_v01.py` 只测 GUI 的 DEMO selftest（6/6），**没测 apply 的 selftest**，所以这个 Windows bug 一路漏到独立评审才发现。
- 在 `verify_v01.py` 增加一项：以 dry-run 方式调用 apply selftest（可 `subprocess` 带 `USENV_DRY_RUN=1` 跑 `python -m us_env.apply`，检查 rc=0 且输出含"5/5"），纳入汇总计数。注意保持"引擎未落地标 SKIP、不误报 FAIL"的既有口径。
- 顺带在 `QUICKSTART.md` 或结果文件补一句：`--dry-run` 的恢复状态只在内存、跨进程 `--restore --dry-run` 会报"无状态"是**设计如此**，真实跨进程恢复须在 Windows 管理员模式执行，避免老大误解。

## 边界与交付

- 只改 `us-env/us_env/apply.py`、`us-env/tools/verify_v01.py`、`us-env/QUICKSTART.md`（如需）；**不改** §3.1 函数签名、不动 nodes/health/gui/main 的既有正确逻辑。
- 全程 dry-run，不在执行机改系统、不写真实节点/凭据。
- 结果写 `results/2026-12-17-doubao-usenv-v01-hardening.result.md`，自评写 `.review.md`（首行 `VERDICT: PASS/FAIL · 总分 x / 40`，评审人标 self）。
- 提交带 `[skip ci]`，显式路径，pull --rebase 后 push。
- 40–50min 干完即提交收工，不追加堆积。
