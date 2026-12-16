# v0.1 独立评审返工加固结果

## 返工点 1：Windows 两个自测入口崩溃

- 根因确认：`_selftest()` 原先只设置内存 `_DRY_BACKEND`，`restore()` 在 Windows 且未设 `USENV_DRY_RUN` 时会误找真实状态文件。
- 修复：`_selftest()` 进入时无条件设置 `USENV_DRY_RUN=1`，再执行原 `_selftest_body()`；在 `finally` 中恢复调用前的环境变量。没有 try/except 吞掉断言或异常，也没有改 `apply/restore/status` 接口和真实主流程。
- 两个入口共用同一保护：`python -m us_env.apply`、`python -m us_env.main --selftest`。

## 返工点 2：把 apply 自测纳入验收网

- `us-env/tools/verify_v01.py` 新增 **apply 自测**项，子进程显式设置 `USENV_DRY_RUN=1` 与 `PYTHONDONTWRITEBYTECODE=1`。
- 同一验收项依次跑两个入口，每个都要求退出码 0 且输出含 `5/5`；任一失败即 FAIL，并保留对应命令和输出摘要。
- `apply.py` 或 `main.py` 尚未落地时标 SKIP，保持既有“不误报 FAIL”口径。
- `QUICKSTART.md` 已说明：dry-run 状态仅在当前进程内存，跨进程 `--restore --dry-run` 报无状态是设计如此；真实跨进程恢复须在 Windows 管理员模式执行。

## 实测证据

| 验证 | 结果 |
|---|---|
| 未设 `USENV_DRY_RUN`，`python3 -m us_env.apply` | rc=0，5/5 |
| 未设 `USENV_DRY_RUN`，`python3 -m us_env.main --selftest` | rc=0，5/5 |
| Linux 进程内模拟 `os.name="nt"` 后调用 `_selftest()` | rc=0，5/5；未触达 WindowsBackend；结束后环境变量已恢复 |
| `python3 tools/verify_v01.py` | **PASS 8 / SKIP 0 / FAIL 0**；新增“apply 自测——双入口均强制 dry-run，5/5 通过” |
| 新进程 `python3 -m us_env.main --restore --dry-run` | rc=1（预期），明确提示当前进程无 dry-run 状态，与手册一致 |

模拟 `nt` 是对平台分支的隔离防回归证据，不冒称真实 Windows 复测；WorkBuddy 的 Windows 本机复核仍应重跑上述两个无 env 入口。

输出留档：`/tmp/hardening-apply-noenv.txt`、`/tmp/hardening-main-noenv.txt`、`/tmp/hardening-simulated-nt.txt`、`/tmp/hardening-verify.txt`、`/tmp/hardening-dry-restore-cross-process.txt`。

## 范围确认

仅修改任务允许的 `us-env/us_env/apply.py`、`us-env/tools/verify_v01.py`、`us-env/QUICKSTART.md`，另写本任务结果/自评并刷新看板；未改 nodes/health/gui/main、设计文档、真实节点或凭据。
