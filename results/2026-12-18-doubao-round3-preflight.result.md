# 结果：v0.2 第三轮离线第二片——preflight 只读预检

来源任务：`tasks/2026-12-18-doubao-round3-preflight.md`；认领提交：`980079c`。

## 1. 交付内容

新增 `us-env/us_env/preflight.py`，实现 `preflight() -> dict`、固定五条只读 PowerShell 查询的真实后端，以及完全离线的注入自测：

- 返回字段严格为 `ok` / `dry_run` / `os_edition` / `build_number` / `os_architecture` / `is_admin` / `virtualization` / `slat` / `sandbox_feature` / `sandbox_executable` / `proxy_path` / `checked_at` / `errors`，顺序和命名与详设 §2.3 一致，不增加推测性字段。
- `PowerShellBackend.run(name, timeout)` 只接受五个固定查询名，以参数数组启动 `powershell.exe`，无 `shell=True`、无调用方命令拼接；查询经 `ConvertTo-Json` 输出，子进程 stdout 使用 UTF-8 strict 解码，单条超时 10 秒。
- `QueryResult(stdout, stderr, returncode)` 是统一注入协议。默认后端只在 Windows 且未强制 dry-run 的真实调用路径执行；非 Windows、强制 dry-run 和全部自测均不触达真实 PowerShell。
- 本片无 Sandbox apply/restore、无功能启用、重启、Sandbox 启动、网络、注册表、状态文件或其它系统写入。

## 2. 判定与 UNKNOWN 口径

1. **版本先判**：只接受 Caption 为 Windows 11、build ≥ 22000 且 SKU 4（Pro）/6（Enterprise）；Win10、Home、Server、Pro N/Workstations 等不放宽。非 Windows 返回 `UNSUPPORTED_OS`，不支持版本返回 `UNSUPPORTED_EDITION`，并且不继续后续查询。
2. **虚拟化证据不混用**：分别解析 SLAT、固件虚拟化和 HypervisorPresent。SLAT 查询不到为 `null`；SLAT false 且 Hypervisor true 返回 `VIRTUALIZATION_EVIDENCE_CONFLICT` 与 `VIRTUALIZATION_UNKNOWN`。只有 SLAT true 且固件开启或 Hypervisor 运行时才判 true；未把 Hypervisor 当作固件开关。
3. **功能与重启**：功能查询成功才确认管理员；权限拒绝为管理员 false，其它无法确认为 `null`。任何非 `Enabled` 状态（含 Disabled、查询 UNKNOWN 和 pending）均附 `SANDBOX_FEATURE_DISABLED`，同时保留具体查询错误；EnablePending/DisablePending/RestartNeeded 或后端 3010 返回 `RESTART_REQUIRED`，功能字段保持 UNKNOWN，不自动重启。
4. **可执行文件**：只接受 `Get-Command` 返回的驱动器绝对 `WindowsSandbox.exe` Source。空结果返回 `SANDBOX_EXECUTABLE_UNKNOWN`；相对路径、多路径、控制字符和 JSON/schema 异常另附 `EXECUTABLE_QUERY_PARSE_FAILED`，字段保持 `null`。
5. **四类后端失败**：命令不存在、超时、解析失败、权限不足分别生成查询粒度的稳定错误码，例如 `PROCESSOR_QUERY_TIMEOUT`、`FEATURE_QUERY_PERMISSION_DENIED`；对应字段保持 `null` / UNKNOWN，且任何错误均阻止真实 `ok=True`。
6. **dry-run 不冒充能力**：合成后端 `dry_run=True`，所有合成报告都附 `DRY_RUN` 且 `ok=False`；真实 `is_admin` / `virtualization` / `slat` 保持 `null`，代理保持 UNKNOWN。OS、功能和 executable 的非空值仅是合成模型回显，不是宿主实测。
7. **代理失败关闭**：`proxy_path` 固定 `UNKNOWN`，不存在 VERIFIED 实现。默认 `networking=True` 附 `PROXY_PATH_UNKNOWN`，即使其它真实主机条件满足也不通过；`networking=False` 只用于明确不申请联网的后续调用，不做任何网络修改。
8. `checked_at` 为 UTC ISO-8601 `Z` 时间；`errors` 为稳定、有序、去重大写错误码，stderr/stdout 不进入报告，避免回显敏感内容。

## 3. 可重放验证

以下均在本轮 Linux 云主机执行，全部 rc=0；preflight 自测只注入内存合成结果：

| 验证 | 结果 | 证据 |
|---|---|---|
| `cd us-env && python3 -m us_env.preflight` | **12/12 PASS**；字段、版本、三态矩阵、功能/重启、exe、四类失败、UTC、dry-run 和代理闸门 | `2026-12-18-doubao-round3-preflight-selftest.txt` |
| `python3 results/evidence/2026-12-18-doubao-round3-preflight-contract.py` | 固定五查询、无写命令、唯一 subprocess 位置、无 Shell、无网络/注册表、dry-run/UNKNOWN 契约 **PASS** | 同名 `.py` / `.txt` |
| `cd us-env && python3 tools/real_machine_check.py --selftest` | **5/5 PASS** | `...-realcheck.txt` |
| `cd us-env && USENV_DRY_RUN=1 python3 -m us_env.apply` | **7/7 PASS** | `...-apply.txt` |
| `cd us-env && USENV_DRY_RUN=1 python3 -m us_env.dns` | **9/9 PASS** | `...-dns.txt` |
| `cd us-env && python3 tools/verify_v01.py` | **PASS 8 / SKIP 0 / FAIL 0** | `...-verify-v01.txt` |

自测没有执行 PowerShell、读取真实系统能力、访问网络、启动 Sandbox 或写入真实 `%LOCALAPPDATA%\UsEnv\`。静态契约脚本只读源码；四套既有回归沿用原有 dry-run/离线口径。

## 4. 最终文件与 LF 归一化 SHA-256

| 文件 | 行数 | SHA-256 |
|---|---:|---|
| `us-env/us_env/preflight.py` | 660 | `b7da6a8ad2225ba38337ec8f8c00bd271aa6520345631f5bc0be418f1656e5c2` |
| `results/evidence/2026-12-18-doubao-round3-preflight-selftest.txt` | 13 | `68a401dc6090a218f247ed72ef971581b6cae7c20787d1cb95cfaefa05997b97` |
| `results/evidence/2026-12-18-doubao-round3-preflight-contract.py` | 110 | `231ac4d423320bec6693719fda7f577bc19e8aeac3e1c8f64b340c4c8c64e011` |
| `results/evidence/2026-12-18-doubao-round3-preflight-contract.txt` | 8 | `9fa95362437097665c083321fdaa0bc1997d92bba32379a8728703d7e04a292e` |
| `results/evidence/2026-12-18-doubao-round3-preflight-realcheck.txt` | 6 | `3f214604463a8c8fa773d57721f592f090bfa8e2b515644bae8994c32db69c63` |
| `results/evidence/2026-12-18-doubao-round3-preflight-apply.txt` | 8 | `ceeadc531321b0b8d25af54e31830b802a3138ee9f2d1deb8f2e835f11a60202` |
| `results/evidence/2026-12-18-doubao-round3-preflight-dns.txt` | 10 | `a628f4232605d87f5809bd808a0a676d13055088aac36eecb6f3110307e4fed3` |
| `results/evidence/2026-12-18-doubao-round3-preflight-verify-v01.txt` | 15 | `4e47ddfd44a79d062efb3ba19737feb57c81bb5baf20695e12d7b7cfd5c4cb6f` |

复算口径：读取文件字节，将 CRLF/CR 归一为 LF 后计算 SHA-256。

## 5. 范围、限制与独立复核方式

- 未修改 `DESIGN_V02.md`、`DESIGN_V02_ROUND3.md`、`sandbox_spec.py`、`apply.py`、`dns.py`、其它既有实现或 `agent-hub/`。上一轮关于 `sandbox_spec.py` 的理论 fd 观察项不属于本任务授权范围，未顺手改动。
- 本轮只有 Linux 合成后端实测，**没有 Windows/PowerShell 真机只读预检结果**。真实 SKU、虚拟化、功能、管理员和 executable 状态均待 WorkBuddy 独立复跑；不得由 12/12 推断 Windows 预检通过。
- 真实代理路径、断网保护、Sandbox 启动、来宾程序和生命周期均不在本片范围；`proxy_path=UNKNOWN` 不是代理验证失败实测，而是本片尚未验证的明确状态。
- 独立方可重跑第 3 节命令，并在 Windows 以默认后端执行 `python3 -c "from us_env.preflight import preflight; print(preflight())"`。该调用只读，但真实输出取决于机器状态；默认联网申请应保留 `PROXY_PATH_UNKNOWN` 并失败关闭。

## 6. 最终仓库验证

- 最终复核时点：**2026-12-18T13:29:23+08:00**。任务首块 front-matter 已原地置为 done，锁已释放，无活跃认领。
- 看板：**75 任务 / 独立评审完成 47 / 待独立评审 25**；本任务显示“待独立评审、self PASS 39/40”。
- 暂存交付快照 `PYTHONDONTWRITEBYTECODE=1 python3 tools/repo_doctor.py`：**任务 75 · 确定问题 0 · 需 Muse 判断 54 · 工具限制 0，rc=0**；selftest PASS，`git diff --cached --check` 通过。
- 提交范围只含新模块、七份证据文件（含静态复核脚本）、结果/自评、任务状态与看板；原设计、既有实现及 agent-hub 零改动。
